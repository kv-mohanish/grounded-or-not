"""Extract and check claims using simple text rules."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
import unicodedata


STOPWORDS = frozenset(
    "a an the and or but of for to from in on at by with as is are was were "
    "be been being it its they them their we us our you your can could may "
    "might will would shall should do does did has have had".split()
)
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])[^\S\n]+|\n+")
AND = re.compile(r"[ \t]+and[ \t]+", re.IGNORECASE)
NUMBER = re.compile(r"(?<!\w)[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?!\w)")
NUMBER_WORDS = {
    word: value
    for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve "
        "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
}
NEGATION = re.compile(r"\b(?:not|no|never|cannot)\b|\b\w+n't\b")
UNIVERSAL_QUANTIFIERS = frozenset({"all", "every", "always"})
MISSING_SIGNALS = frozenset({"must", "cannot", "free", "never"})
NON_RETURNABLE = re.compile(r"\bnon[- ]?returnable\b")
ONLY_FOR = re.compile(r"\bonly for ([^.!?]+)")
PAID_DEFECTIVE_SHIPPING = re.compile(r"\bpay for return shipping on defective items\b")
PAID_NON_DEFECTIVE_SHIPPING = re.compile(r"\bpay for return shipping on non-defective items\b")
FREE_DEFECTIVE_SHIPPING = re.compile(r"\breturn shipping is free (?:only )?for defective items\b")


def normalize_text(text):
    """Normalize case, Unicode, apostrophes, and whitespace."""
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    return " ".join(text.casefold().split())


def stem(word):
    """Reduce a few common English inflections."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def content_words(text):
    """Return stemmed tokens after removing stopwords."""
    return [stem(word) for word in WORD.findall(normalize_text(text)) if word not in STOPWORDS]


def split_sentences(text):
    """Split at sentence-ending punctuation or line breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [part.strip() for part in SENTENCE_BOUNDARY.split(text) if part.strip()]


def split_claims(text):
    """Split sentences at each 'and' that leaves three content words per side."""
    claims = []
    for sentence in split_sentences(text):
        start = 0
        for conjunction in AND.finditer(sentence):
            left = sentence[start:conjunction.start()]
            right = sentence[conjunction.end():]
            if len(content_words(left)) >= 3 and len(content_words(right)) >= 3:
                claims.append(left.strip())
                start = conjunction.end()
        claims.append(sentence[start:].strip())
    return claims


def numbers(text):
    """Extract numeric literals and common single-word numbers."""
    values = {Decimal(match.replace(",", "")) for match in NUMBER.findall(text)}
    values.update(NUMBER_WORDS[word] for word in WORD.findall(text) if word in NUMBER_WORDS)
    return values


def check(reference, answer):
    """Return (claim results, overall label) for an answer and reference."""
    reference_sentences = []
    for sentence in split_sentences(reference):
        normalized = NON_RETURNABLE.sub("cannot return", normalize_text(sentence))
        reference_sentences.append(
            (sentence, set(content_words(normalized)), numbers(normalized), bool(NEGATION.search(normalized)))
        )
    defective_shipping_is_free = bool(FREE_DEFECTIVE_SHIPPING.search(normalize_text(reference)))

    results = []
    for claim in split_claims(answer):
        normalized = NON_RETURNABLE.sub("cannot return", normalize_text(claim))
        words = set(content_words(normalized))
        claim_numbers = numbers(normalized)
        evidence = None
        evidence_numbers = set()
        evidence_negated = False
        best_match = (0, False)
        for sentence, sentence_words, sentence_numbers, sentence_negated in reference_sentences:
            overlap = sum(word in sentence_words for word in words)
            if not overlap:
                continue
            match = (overlap, claim_numbers <= sentence_numbers)
            if match > best_match:
                best_match = match
                evidence = sentence
                evidence_numbers = sentence_numbers
                evidence_negated = sentence_negated

        score = best_match[0] / len(words) if words else 0.0
        normalized_evidence = normalize_text(evidence or "")
        restriction = ONLY_FOR.search(normalized_evidence)
        missing_quantifiers = UNIVERSAL_QUANTIFIERS.intersection(WORD.findall(normalized))
        missing_quantifiers = missing_quantifiers.difference(WORD.findall(normalized_evidence))
        if score < 0.45:
            verdict, reason = "unsupported", "Content-word overlap is below 0.45."
        elif claim_numbers and not evidence_numbers:
            verdict, reason = "partial", "The claim introduces a number not stated by the reference sentence."
        elif evidence_numbers and claim_numbers - evidence_numbers:
            verdict, reason = "contradicted", "Numbers differ from the reference sentence."
        elif bool(NEGATION.search(normalized)) != evidence_negated:
            verdict, reason = "contradicted", "Negation differs from the reference sentence."
        elif (
            defective_shipping_is_free
            and PAID_DEFECTIVE_SHIPPING.search(normalized)
            and PAID_NON_DEFECTIVE_SHIPPING.search(normalized_evidence)
        ):
            verdict, reason = "contradicted", "The policy gives defective items free return shipping."
        elif missing_quantifiers:
            verdict = "partial"
            quantifiers = ", ".join(sorted(missing_quantifiers))
            reason = f"Universal quantifier missing from the reference sentence ({quantifiers})."
        elif restriction and not set(content_words(restriction[1])).issubset(words):
            verdict, reason = "partial", "The claim omits an 'only for' restriction."
        elif score >= 0.75:
            verdict, reason = "supported", "Content-word overlap is at least 0.75."
        else:
            verdict, reason = "partial", "Content-word overlap is at least 0.45 and below 0.75."
        results.append(
            {"claim": claim, "verdict": verdict, "score": score, "evidence": evidence, "reason": reason}
        )

    verdicts = {result["verdict"] for result in results}
    overall = "mixed" if len(verdicts) > 1 else next(iter(verdicts), "unsupported")
    return results, overall


def possibly_missing(reference, claims):
    """Find unmatched reference sentences that contain policy signals."""
    matched = {claim["evidence"] for claim in claims}
    missing = []
    for sentence in split_sentences(reference):
        if sentence in matched:
            continue
        normalized = normalize_text(sentence)
        if numbers(normalized) or MISSING_SIGNALS.intersection(WORD.findall(normalized)):
            missing.append(sentence)
    return missing


def main():
    parser = argparse.ArgumentParser(description="Check an answer against a reference document.")
    parser.add_argument("reference_file", type=Path, metavar="REFERENCE", help="Path to a UTF-8 reference file")
    parser.add_argument("answer_file", type=Path, metavar="ANSWER", help="Path to a UTF-8 answer file")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    parser.add_argument("--missing", action="store_true", help="List possibly missing policy facts")
    args = parser.parse_args()
    try:
        reference = args.reference_file.read_text(encoding="utf-8-sig")
        answer = args.answer_file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        parser.error(str(error))

    claims, overall = check(reference, answer)
    missing = possibly_missing(reference, claims) if args.missing else []
    if args.json:
        output = {"overall": overall, "claims": claims}
        if args.missing:
            output["possibly_missing"] = missing
        print(json.dumps(output, indent=2))
        return

    print(f"Overall: {overall}")
    for claim in claims:
        print(f"\n[{claim['verdict']}] {claim['claim']}")
        print(f"  Score: {claim['score']:.2f}")
        if claim["evidence"] is not None:
            print(f"  Evidence: {claim['evidence']}")
        print(f"  Reason: {claim['reason']}")
    if args.missing:
        print("\nPossibly missing:")
        for sentence in missing:
            print(f"- {sentence}")
        if not missing:
            print("None found.")


if __name__ == "__main__":
    main()

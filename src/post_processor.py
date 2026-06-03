import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from config import DOMAIN_WORDS_FILE, ENGLISH_WORDS_FILE, OCR_CORRECTIONS_FILE

try:
    from spellchecker import SpellChecker
except ImportError:  # pragma: no cover - optional dependency
    SpellChecker = None


POS_TAGS = {
    "adj",
    "adv",
    "art",
    "aux",
    "conj",
    "det",
    "int",
    "n",
    "num",
    "phr",
    "prep",
    "pron",
    "v",
    "vi",
    "vt",
}
POS_ALIAS_MAP = {
    "a": "adj.",
    "ad": "adj.",
    "adj": "adj.",
    "adg": "adj.",
    "adjj": "adj.",
    "ady": "adj.",
    "adyj": "adj.",
    "aels": "adj.",
    "alj": "adj.",
    "anlj": "adj.",
    "atj": "adj.",
    "aty": "adj.",
    "m": "n.",
    "n": "n.",
    "nn": "n.",
    "pron": "pron.",
    "v": "v.",
    "vi": "vi.",
    "vt": "vt.",
}
WORD_PATTERN = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")
POS_LINE_PATTERN = re.compile(
    r"^(?P<tag>" + "|".join(sorted(POS_TAGS, key=len, reverse=True)) + r")([.．。]?)\s*(?P<rest>.*)$",
    flags=re.IGNORECASE,
)
FORMATTED_ENTRY_PATTERN = re.compile(
    r"^(?P<head>[A-Za-z][A-Za-z'-]{2,})\s+(?P<pos>(?:adj|adv|n|v|vi|vt|pron)\.)\s+(?P<definition>.+)$",
    flags=re.IGNORECASE,
)


@dataclass
class RefinementResult:
    refined_text: str
    changes: list[str]


class PostProcessor:
    """Apply lightweight offline cleanup and spelling corrections."""

    def __init__(
        self,
        corrections_file: Path | None = None,
        domain_words_file: Path | None = None,
        english_words_file: Path | None = None,
    ) -> None:
        self._corrections = self._load_corrections(
            corrections_file or OCR_CORRECTIONS_FILE
        )
        self._domain_words = self._load_word_list(
            domain_words_file or DOMAIN_WORDS_FILE
        )
        self._english_words = self._load_word_list(
            english_words_file or ENGLISH_WORDS_FILE
        )
        self._spellchecker = SpellChecker(distance=1) if SpellChecker else None
        self._load_spellchecker_words()

    def refine_text(self, text: str) -> RefinementResult:
        if not text.strip():
            return RefinementResult("未识别到文本内容。", [])

        lines = self._prepare_lines(text)
        all_changes: list[str] = []
        normalized_lines: list[str] = []

        for line in lines:
            normalized = self._normalize_line(line)
            corrected, changes = self._correct_line(normalized)
            normalized_lines.append(corrected)
            all_changes.extend(changes)

        refined_lines = self._restructure_entries(normalized_lines)
        refined_text = "\n".join(line for line in refined_lines if line.strip()).strip()
        return RefinementResult(refined_text or "未识别到文本内容。", all_changes)

    def format_final_text(self, text: str) -> str:
        """Flatten vocabulary-style entries into single-line output."""
        if not text.strip():
            return "未识别到文本内容。"

        lines = [
            line.strip()
            for line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
            if line.strip()
        ]
        formatted: list[str] = []
        review_mode = False
        index = 0

        while index < len(lines):
            line = lines[index]

            if line == "待复核：":
                review_mode = True
                formatted.append(line)
                index += 1
                continue

            if review_mode:
                formatted.append(line)
                index += 1
                continue

            if self._is_headword(line):
                entry_parts = [line]
                index += 1

                while index < len(lines):
                    next_line = lines[index]
                    if next_line == "待复核：" or self._is_headword(next_line):
                        break
                    entry_parts.append(next_line)
                    index += 1

                formatted.append(self._join_entry_parts(entry_parts))
                continue

            formatted.append(self._format_entry_line(line))
            index += 1

        return "\n".join(formatted).strip() or "未识别到文本内容。"

    def _prepare_lines(self, text: str) -> list[str]:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        raw_lines = [line.strip() for line in normalized.splitlines()]

        lines: list[str] = []
        previous_blank = False

        for line in raw_lines:
            if not line:
                if not previous_blank:
                    lines.append("")
                previous_blank = True
                continue

            previous_blank = False
            lines.append(line)

        return [line for line in lines if line]

    def _normalize_line(self, line: str) -> str:
        normalized = line
        normalized = re.sub(r"\s+", " ", normalized).strip()
        normalized = re.sub(r"([A-Za-z]{1,6})(?=[\u4e00-\u9fff])", r"\1 ", normalized)
        normalized = re.sub(r"(?<=[\u4e00-\u9fff])([A-Za-z]{2,})", r" \1", normalized)
        normalized = self._normalize_pos_alias_tokens(normalized)
        normalized = self._normalize_pos_prefix(normalized)
        normalized = re.sub(r"\s*([,;:])\s*", r"\1 ", normalized)
        normalized = re.sub(r"\.\s*", ". ", normalized)
        normalized = re.sub(r"\s{2,}", " ", normalized).strip()
        return normalized

    def _correct_line(self, line: str) -> tuple[str, list[str]]:
        changes: list[str] = []

        def replace(match: re.Match[str]) -> str:
            token = match.group(0)
            replacement = self._suggest_replacement(token)

            if replacement is None or replacement == token:
                return token

            changes.append(f"{token} -> {replacement}")
            return replacement

        return WORD_PATTERN.sub(replace, line), changes

    def _suggest_replacement(self, token: str) -> str | None:
        lower_token = token.lower()

        if lower_token in POS_TAGS or len(lower_token) < 4:
            return None

        if lower_token in self._corrections:
            return self._match_case(token, self._corrections[lower_token])

        if lower_token in self._domain_words or lower_token in self._english_words:
            return None

        lexicon_candidate = self._find_lexicon_candidate(lower_token)
        if lexicon_candidate is not None:
            return self._match_case(token, lexicon_candidate)

        if self._spellchecker is None:
            return None

        unknown = self._spellchecker.unknown([lower_token])
        if not unknown:
            return None

        candidate = self._spellchecker.correction(lower_token)
        if not candidate or candidate == lower_token:
            return None

        if not self._is_safe_correction(lower_token, candidate):
            return None

        return self._match_case(token, candidate)

    def _find_lexicon_candidate(self, token: str) -> str | None:
        for lexicon in (self._domain_words, self._english_words):
            candidate = self._best_lexicon_match(token, lexicon)
            if candidate is not None:
                return candidate
        return None

    def _best_lexicon_match(self, token: str, lexicon: set[str]) -> str | None:
        best_candidate: str | None = None
        best_ratio = 0.0

        for candidate in lexicon:
            if candidate[1:] == token or token[1:] == candidate:
                return candidate

            if abs(len(candidate) - len(token)) > 2:
                continue

            if token[0] != candidate[0]:
                continue

            ratio = SequenceMatcher(a=token, b=candidate).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_candidate = candidate

        if best_candidate and self._is_safe_correction(token, best_candidate):
            return best_candidate

        return None

    def _load_spellchecker_words(self) -> None:
        if self._spellchecker is None:
            return

        if self._domain_words:
            self._spellchecker.word_frequency.load_words(self._domain_words)
        if self._english_words:
            self._spellchecker.word_frequency.load_words(self._english_words)

    def _restructure_entries(self, lines: list[str]) -> list[str]:
        entries: list[dict[str, list[str] | str]] = []
        review_lines: list[str] = []
        current_entry: dict[str, list[str] | str] | None = None

        for line in lines:
            if not line.strip():
                continue

            headword, remainder = self._extract_entry_start(line)

            if headword:
                if current_entry:
                    entries.append(current_entry)

                current_entry = {"headword": headword, "details": []}

                if remainder:
                    current_entry["details"].append(remainder)
                continue

            if current_entry and self._looks_like_entry_detail(line):
                current_entry["details"].append(line)
                continue

            if current_entry:
                entries.append(current_entry)
                current_entry = None

            review_lines.append(line)

        if current_entry:
            entries.append(current_entry)

        if not entries:
            return lines

        formatted: list[str] = []
        for entry in entries:
            headword = str(entry["headword"])
            details = self._collapse_details(entry["details"])
            formatted.append(headword)
            formatted.extend(details or ["[待补充释义]"])
            formatted.append("")

        if review_lines:
            formatted.append("待复核：")
            formatted.extend(review_lines)

        return formatted

    def _extract_entry_start(self, line: str) -> tuple[str | None, str]:
        stripped = line.strip()
        if self._is_headword(stripped):
            return stripped, ""

        match = re.match(
            r"^(?P<head>[A-Za-z][A-Za-z'-]{3,})(?P<rest>(?:\s+.*)?)$",
            stripped,
        )
        if not match:
            return None, ""

        headword = match.group("head")
        if not self._is_likely_dictionary_word(headword):
            return None, ""

        rest = match.group("rest").strip()
        if not rest:
            return headword, ""

        if self._looks_like_entry_detail(rest):
            return headword, rest

        return None, ""

    def _looks_like_entry_detail(self, line: str) -> bool:
        stripped = line.strip()
        if not stripped:
            return False

        if self._contains_chinese(stripped):
            return True

        if self._is_pos_only(stripped):
            return True

        if self._starts_with_pos(stripped):
            return True

        if stripped in {"v.", "n.", "adj.", "adv.", "vi.", "vt.", "pron."}:
            return True

        return False

    def _collapse_details(self, details: list[str]) -> list[str]:
        if not details:
            return []

        collapsed: list[str] = []
        index = 0

        while index < len(details):
            current = details[index].strip()

            if self._is_pos_only(current):
                pos = self._normalize_pos_only(current)
                if index + 1 < len(details):
                    next_line = details[index + 1].strip()
                    collapsed.append(f"{pos} {next_line}".strip())
                    index += 2
                    continue

                collapsed.append(pos)
                index += 1
                continue

            collapsed.append(current)
            index += 1

        return collapsed

    @staticmethod
    def _join_entry_parts(parts: list[str]) -> str:
        joined = " ".join(part.strip() for part in parts if part.strip())
        joined = re.sub(r"\s{2,}", " ", joined).strip()
        joined = re.sub(r"\s+([,;:])", r"\1", joined)
        return PostProcessor._format_entry_line(joined)

    def _is_likely_dictionary_word(self, token: str) -> bool:
        lower = token.lower()
        return (
            lower in self._domain_words
            or lower in self._english_words
            or lower in self._corrections.values()
        )

    @staticmethod
    def _is_safe_correction(source: str, candidate: str) -> bool:
        ratio = SequenceMatcher(a=source, b=candidate).ratio()
        return ratio >= 0.80 and abs(len(source) - len(candidate)) <= 2

    @staticmethod
    def _match_case(source: str, replacement: str) -> str:
        if source.isupper():
            return replacement.upper()
        if source.istitle():
            return replacement.title()
        return replacement

    @staticmethod
    def _load_corrections(corrections_file: Path) -> dict[str, str]:
        if not corrections_file.exists():
            return {}

        data = json.loads(corrections_file.read_text(encoding="utf-8"))
        return {key.lower(): value for key, value in data.items()}

    @staticmethod
    def _load_word_list(word_list_file: Path) -> set[str]:
        if not word_list_file.exists():
            return set()

        words: set[str] = set()
        for line in word_list_file.read_text(encoding="utf-8").splitlines():
            word = line.strip().lower()
            if not word or word.startswith("#"):
                continue
            words.add(word)

        return words

    @staticmethod
    def _is_headword(line: str) -> bool:
        return bool(re.fullmatch(r"[A-Za-z][A-Za-z'-]{2,}", line))

    @staticmethod
    def _is_pos_only(line: str) -> bool:
        normalized = line.strip().strip(".．。").lower()
        return normalized in POS_TAGS

    def _starts_with_pos(self, line: str) -> bool:
        return bool(POS_LINE_PATTERN.match(line))

    @staticmethod
    def _normalize_pos_only(line: str) -> str:
        normalized = line.strip().strip(".．。").lower()
        return POS_ALIAS_MAP.get(normalized, f"{normalized}.")

    def _normalize_pos_prefix(self, line: str) -> str:
        match = POS_LINE_PATTERN.match(line)
        if not match:
            return line

        tag = match.group("tag").lower()
        rest = match.group("rest").strip()

        if not rest:
            return f"{tag}."

        return f"{tag}. {rest}"

    @staticmethod
    def _contains_chinese(text: str) -> bool:
        return bool(re.search(r"[\u4e00-\u9fff]", text))

    def _normalize_pos_alias_tokens(self, line: str) -> str:
        def replace(match: re.Match[str]) -> str:
            token = match.group(0)
            replacement = POS_ALIAS_MAP.get(token.lower())
            return replacement if replacement else token

        return re.sub(r"\b[A-Za-z]{1,5}\b", replace, line)

    @staticmethod
    def _format_entry_line(line: str) -> str:
        match = FORMATTED_ENTRY_PATTERN.match(line.strip())
        if not match:
            return line.strip()

        head = match.group("head")
        pos = match.group("pos").lower()
        definition = match.group("definition").strip()
        definition = re.sub(r"\s{2,}", " ", definition)
        return f"{head}  |  {pos}  |  {definition}"

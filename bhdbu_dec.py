#!/usr/bin/env python3
"""
bhdbu-dec - Interactive Unix CLI decoder for Bits, Hex, Decimal, Bytes, and Unicode/ASCII.
"""

import argparse
import base64
import re
import sys

try:
    import readline  # noqa: F401
except ImportError:
    pass

# Safety cap (~64 KB of input text) to prevent accidental memory/CPU spikes on huge pastes
MAX_INPUT_CHARS = 65_536

_SIMPLE_ESCAPES = {
    "\\": 0x5C,
    "'": 0x27,
    '"': 0x22,
    "a": 0x07,
    "b": 0x08,
    "f": 0x0C,
    "n": 0x0A,
    "r": 0x0D,
    "t": 0x09,
    "v": 0x0B,
}

MODE_ALIASES = {
    "1": "bits", "b": "bits", "bits": "bits",
    "2": "hex", "h": "hex", "hex": "hex",
    "3": "decimal", "d": "decimal", "dec": "decimal", "decimal": "decimal",
    "4": "bytes", "e": "bytes", "bytes": "bytes",
    "5": "ascii", "a": "ascii", "ascii": "ascii",
    "6": "utf8", "u": "utf8", "u8": "utf8", "utf8": "utf8", "utf-8": "utf8",
    "7": "utf16", "u16": "utf16", "utf16": "utf16", "utf-16": "utf16", "utf16le": "utf16",
}


def _check_length(s: str) -> None:
    if len(s) > MAX_INPUT_CHARS:
        raise ValueError(f"Input exceeds maximum allowed length ({MAX_INPUT_CHARS} characters).")


def _normalize_width(w: int | None) -> int | None:
    """Convert width argument (1,2,4,8 bytes or 16,32,64 bits) into byte count."""
    if w is None:
        return None
    if w in (1, 2, 4, 8):
        return w
    if w in (16, 32, 64):
        return w // 8
    raise ValueError("Unsupported width: use 1, 2, 4, 8 (bytes) or 16, 32, 64 (bits).")


def _apply_width_and_endian(
    data: bytes,
    width_bytes: int | None = None,
    little_endian: bool = False,
    sign_extend: bool = False,
) -> bytes:
    """Pad/validate data to a target register byte width (big-endian base), then flip if little-endian."""
    out = data
    if width_bytes is not None:
        if len(out) > width_bytes:
            raise ValueError(
                f"Value requires {len(out)} bytes, which exceeds requested width of {width_bytes} byte(s)."
            )
        if len(out) < width_bytes:
            pad_byte = b"\xff" if (sign_extend and (out[0] & 0x80)) else b"\x00"
            out = (pad_byte * (width_bytes - len(out))) + out

    if little_endian:
        out = out[::-1]
    return out


def _signed_int_to_twos_complement(val: int, width_bytes: int | None = None) -> bytes:
    """Encode a negative integer into whole-byte two's complement representation."""
    min_bytes = ((val + 1).bit_length() + 8) // 8
    target_bytes = width_bytes if width_bytes is not None else min_bytes
    if target_bytes < min_bytes:
        raise ValueError(
            f"Signed value {val} requires at least {min_bytes} byte(s), cannot fit in {target_bytes}."
        )
    return val.to_bytes(target_bytes, byteorder="big", signed=True)


def decode_from_bits(s: str) -> bytes:
    _check_length(s)
    # Strip whitespace, underscores, and 0b/0B prefixes
    tokens = s.replace("_", " ").split()
    cleaned_parts = []
    for tok in tokens:
        if tok.lower().startswith("0b"):
            tok = tok[2:]
        cleaned_parts.append(tok)
    cleaned = "".join(cleaned_parts)

    if not cleaned:
        raise ValueError("Empty bit input.")
    if not (set(cleaned) <= {"0", "1"}):
        raise ValueError("Non-binary characters found in bitstream (use only 0, 1, spaces, '_', or '0b').")

    # Auto left-pad with zeros to the nearest byte boundary if needed
    rem = len(cleaned) % 8
    if rem != 0:
        cleaned = ("0" * (8 - rem)) + cleaned

    return int(cleaned, 2).to_bytes(len(cleaned) // 8, byteorder="big")


def decode_from_hex(s: str) -> bytes:
    _check_length(s)
    # Remove common hex prefixes and separators (0x, 0X, \x, spaces, colons, commas, hyphens, underscores)
    cleaned = re.sub(r"(?i)0x|\\x", "", s.strip())
    cleaned = re.sub(r"[\s:,_-]+", "", cleaned)
    if not cleaned:
        raise ValueError("Empty hex input.")
    if len(cleaned) % 2 != 0:
        cleaned = "0" + cleaned
    try:
        return bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError("Invalid hexadecimal characters found.") from exc


def decode_from_decimal(
    s: str,
    negate: bool = False,
    width_bytes: int | None = None,
    little_endian: bool = False,
) -> tuple[bytes, bool]:
    """
    Decode decimal input. Returns (decoded_bytes_in_big_endian_or_flipped, is_little_endian_applied).
    Supports inline modifiers in interactive mode: -s/--signed, -w/--width <N>, -l/--le.
    """
    _check_length(s)
    raw_tokens = [t.strip() for t in s.replace(",", " ").split() if t.strip()]
    if not raw_tokens:
        raise ValueError("Empty decimal input.")

    tokens: list[str] = []
    i = 0
    while i < len(raw_tokens):
        tok = raw_tokens[i]
        if tok in ("-s", "--signed"):
            negate = True
            i += 1
        elif tok in ("-l", "--le", "--little-endian"):
            little_endian = True
            i += 1
        elif tok in ("-w", "--width"):
            if i + 1 >= len(raw_tokens):
                raise ValueError("Missing width value after '-w' / '--width'.")
            try:
                width_bytes = _normalize_width(int(raw_tokens[i + 1], 10))
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
            i += 2
        else:
            tokens.append(tok)
            i += 1

    if not tokens:
        raise ValueError("Missing decimal value after modifier(s).")

    try:
        if len(tokens) == 1:
            val = int(tokens[0], 10)
            if negate and val != 0:
                val = -abs(val)

            if val < 0:
                data = _signed_int_to_twos_complement(val, width_bytes=width_bytes)
                if little_endian:
                    data = data[::-1]
                return data, little_endian

            if val == 0:
                base = b"\x00"
            else:
                byte_len = (val.bit_length() + 7) // 8
                base = val.to_bytes(byte_len, byteorder="big")

            data = _apply_width_and_endian(base, width_bytes=width_bytes, little_endian=little_endian)
            return data, little_endian

        if width_bytes is not None:
            raise ValueError("Width (-w/--width) applies to a single integer, not a multi-byte list.")

        out = bytearray()
        for t in tokens:
            val = int(t, 10)
            if negate and val > 0:
                val = -val
            if -128 <= val < 0:
                out.append(val & 0xFF)
            elif 0 <= val <= 255:
                out.append(val)
            else:
                raise ValueError(f"Byte value out of range (-128 to 255): {val}")

        data = bytes(out)
        if little_endian:
            data = data[::-1]
        return data, little_endian

    except ValueError as exc:
        msg = str(exc)
        if "Exceeds the limit" in msg:
            raise ValueError("Decimal integer has too many digits to convert safely.") from exc
        if "invalid literal" in msg:
            raise ValueError("Invalid decimal integer found.") from exc
        raise


def decode_from_escape_bytes(s: str) -> bytes:
    _check_length(s)
    cleaned = s.strip()
    if not cleaned:
        raise ValueError("Empty bytes input.")
    if (cleaned.startswith('b"') and cleaned.endswith('"')) or (
        cleaned.startswith("b'") and cleaned.endswith("'")
    ):
        cleaned = cleaned[2:-1]
        if not cleaned:
            raise ValueError("Empty bytes literal.")

    out = bytearray()
    i = 0
    n = len(cleaned)
    while i < n:
        ch = cleaned[i]
        if ch != "\\":
            code = ord(ch)
            if code > 0xFF:
                raise ValueError(f"Non-byte character '{ch}' (U+{code:04X}) in byte literal.")
            out.append(code)
            i += 1
            continue

        i += 1
        if i >= n:
            raise ValueError("Trailing backslash at end of input.")

        esc = cleaned[i]
        if esc in _SIMPLE_ESCAPES:
            out.append(_SIMPLE_ESCAPES[esc])
            i += 1
        elif esc == "x":
            if i + 2 >= n:
                raise ValueError("Incomplete \\xHH hex escape sequence.")
            hex_part = cleaned[i + 1 : i + 3]
            try:
                out.append(int(hex_part, 16))
            except ValueError as exc:
                raise ValueError(f"Invalid hex escape '\\x{hex_part}'.") from exc
            i += 3
        elif "0" <= esc <= "7":
            oct_digits = esc
            i += 1
            for _ in range(2):
                if i < n and "0" <= cleaned[i] <= "7":
                    oct_digits += cleaned[i]
                    i += 1
                else:
                    break
            val = int(oct_digits, 8)
            if val > 0xFF:
                raise ValueError(f"Octal escape '\\{oct_digits}' exceeds byte max (0377).")
            out.append(val)
        else:
            raise ValueError(f"Unsupported escape sequence '\\{esc}'.")

    return bytes(out)


def decode_from_ascii(s: str) -> bytes:
    _check_length(s)
    if not s:
        raise ValueError("Empty ASCII input.")
    try:
        return s.encode("latin1")
    except UnicodeEncodeError as exc:
        raise ValueError("Input contains characters outside single-byte ASCII/Latin-1 range.") from exc


def decode_from_utf8(s: str) -> bytes:
    _check_length(s)
    if not s:
        raise ValueError("Empty UTF-8 input.")
    return s.encode("utf-8")


def decode_from_utf16(s: str) -> bytes:
    _check_length(s)
    if not s:
        raise ValueError("Empty UTF-16 input.")
    # Encode as clean UTF-16LE without prepending a 2-byte BOM (standard for CTF/Windows payloads)
    return s.encode("utf-16le")


DECODERS = {
    "bits": decode_from_bits,
    "hex": decode_from_hex,
    "decimal": decode_from_decimal,
    "bytes": decode_from_escape_bytes,
    "ascii": decode_from_ascii,
    "utf8": decode_from_utf8,
    "utf16": decode_from_utf16,
}


def decode_input(
    mode: str,
    raw_value: str,
    negate: bool = False,
    width_bytes: int | None = None,
    little_endian: bool = False,
) -> tuple[bytes, bool]:
    """Unified entry point returning (final_bytes, little_endian_active)."""
    if mode == "decimal":
        return decode_from_decimal(
            raw_value,
            negate=negate,
            width_bytes=width_bytes,
            little_endian=little_endian,
        )

    data = DECODERS[mode](raw_value)
    if width_bytes is not None or little_endian:
        if mode in ("ascii", "utf8", "utf16") and width_bytes is not None:
            raise ValueError("Width (-w/--width) is only supported for numeric/byte modes (bits, hex, decimal, bytes).")
        data = _apply_width_and_endian(data, width_bytes=width_bytes, little_endian=little_endian)
    return data, little_endian


def format_escape_bytes(data: bytes) -> str:
    return "".join(f"\\x{b:02x}" for b in data)


def encode_to_bits_compact(data: bytes) -> str:
    return "".join(f"{b:08b}" for b in data)


def encode_to_bits_grouped(data: bytes) -> str:
    return " ".join(f"{b:08b}" for b in data)


def format_decimal_bytes(data: bytes) -> str:
    return " ".join(str(b) for b in data)


def format_ascii_safe(data: bytes) -> str:
    parts = []
    for b in data:
        if 0x20 <= b <= 0x7E:
            parts.append(chr(b))
        else:
            parts.append(f"<0x{b:02x}>")
    return "".join(parts)


def format_utf8_safe(data: bytes) -> str:
    try:
        decoded = data.decode("utf-8")
    except UnicodeDecodeError:
        return "<invalid UTF-8 sequence>"
    return "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in decoded)


def format_utf16_safe(data: bytes) -> str:
    if len(data) % 2 != 0:
        return "<invalid UTF-16LE sequence (odd byte length)>"
    try:
        # Respect BOM if present, otherwise decode as UTF-16LE
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            decoded = data.decode("utf-16")
        else:
            decoded = data.decode("utf-16le")
    except UnicodeDecodeError:
        return "<invalid UTF-16 sequence>"
    return "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in decoded)


def _safe_int_str(val: int) -> str:
    try:
        return str(val)
    except ValueError:
        return "<integer exceeds Python safe digit conversion limit>"


def print_conversions(data: bytes, mode: str, little_endian: bool = False) -> None:
    bits_compact = encode_to_bits_compact(data)
    bits_grouped = encode_to_bits_grouped(data)
    hex_out = data.hex()
    escaped_out = format_escape_bytes(data)
    b64_out = base64.b64encode(data).decode("ascii")
    dec_bytes_out = format_decimal_bytes(data)
    ascii_out = format_ascii_safe(data)
    utf8_out = format_utf8_safe(data)
    utf16_out = format_utf16_safe(data)

    byte_order = "little" if little_endian else "big"
    dec_int_out = int.from_bytes(data, byteorder=byte_order, signed=False)
    signed_int_out = int.from_bytes(data, byteorder=byte_order, signed=True)

    dec_uint_str = _safe_int_str(dec_int_out)
    dec_sint_str = _safe_int_str(signed_int_out)

    endian_tag = " [Little-Endian]" if little_endian else ""
    print(f"\n--- Results ({len(data)} byte{'s' if len(data) != 1 else ''}{endian_tag}) ---")

    # [1] Bits - separate lines for compact and grouped when multi-byte
    if mode != "bits":
        if len(data) == 1:
            print(f"Bits:             {bits_compact}")
        else:
            print(f"Bits (compact):   {bits_compact}")
            print(f"Bits (grouped):   {bits_grouped}")
    elif len(data) > 1:
        # Even in bits mode, having both compact & grouped normalized views is handy
        print(f"Bits (compact):   {bits_compact}")
        print(f"Bits (grouped):   {bits_grouped}")

    # [2] Hex
    if mode != "hex":
        print(f"Hex:              {hex_out}")
    if len(data) > 1 and not little_endian:
        le_hex = data[::-1].hex()
        print(f"Hex (LE bytes):   {le_hex}")

    # [3] Decimal
    if mode != "decimal":
        print(f"Decimal (bytes):  {dec_bytes_out}")
    print(f"Decimal (uint):   {dec_uint_str}")
    print(f"Decimal (2's c):  {dec_sint_str}")

    # [4] Bytes & Shell / Base64
    if mode != "bytes":
        print(f'Python bytes:     b"{escaped_out}"')
        if len(data) > 1 and not little_endian:
            le_escaped = format_escape_bytes(data[::-1])
            print(f'Python bytes LE:  b"{le_escaped}"')
        print(f"Shell printf:     printf '{escaped_out}'")
    print(f"Base64:           {b64_out}")

    # [5-7] Text / Unicode
    if mode != "ascii":
        print(f"ASCII:            {ascii_out}")
    if mode != "utf8":
        print(f"UTF-8:            {utf8_out}")
    if mode != "utf16":
        print(f"UTF-16LE:         {utf16_out}")
    print()


def ask_mode() -> str:
    print("\nSelect input format:")
    print("  [1] bits    (e.g. 11100010, 0b101, or 01000001_01000010)")
    print("  [2] hex     (e.g. deadbeef, 0xe4, de:ad:be:ef, or \\xe4\\xed)")
    print("  [3] decimal (e.g. 133, -s 35, -35 -w 4 -l, or 228 237 128)")
    print("  [4] bytes   (e.g. \\xe4\\xed\\x80\\x82 or b'\\xe2')")
    print("  [5] ascii   (e.g. hello or password)")
    print("  [6] utf8    (e.g. Unicode text or emoji)")
    print("  [7] utf16   (e.g. text to encode as UTF-16LE)")
    print("  (Tip: type ':h <val>', ':b <val>', ':d <val>' at any prompt for quick switch/eval)")
    print("  (Type 'exit' or press Ctrl+C to quit)")

    while True:
        choice = input("Choice [1-7]: ").strip().lower()
        if choice == "exit":
            sys.exit(0)
        if choice in MODE_ALIASES:
            return MODE_ALIASES[choice]
        print("Invalid choice. Enter 1-7, format name, or 'exit'.")


def interactive_loop(
    initial_mode: str | None = None,
    default_width: int | None = None,
    default_le: bool = False,
) -> None:
    mode = initial_mode if initial_mode else ask_mode()

    while True:
        if mode == "decimal":
            prompt = (
                "Enter [DECIMAL] value ('-s'/'-w N'/'-l' allowed, ':mode', 'change', 'exit'): "
            )
        else:
            prompt = f"Enter [{mode.upper()}] value (':mode [val]', 'change', 'exit'): "

        raw_input = input(prompt)
        stripped = raw_input.strip()
        cmd = stripped.lower()

        if cmd == "exit":
            break
        if cmd == "change":
            mode = ask_mode()
            continue
        if not stripped:
            continue

        # Fast-switch or one-line evaluation via ':alias' or ':alias <value>'
        target_mode = mode
        payload = raw_input
        if stripped.startswith(":"):
            parts = stripped[1:].split(maxsplit=1)
            if parts and parts[0].lower() in MODE_ALIASES:
                resolved = MODE_ALIASES[parts[0].lower()]
                if len(parts) == 1:
                    mode = resolved
                    continue
                target_mode = resolved
                payload = parts[1]
            else:
                print(
                    "[Error] Unknown fast-switch mode. Use :b, :h, :d, :e, :a, :u8, :u16 (e.g. ':h deadbeef').\n",
                    file=sys.stderr,
                )
                continue

        try:
            data, le_used = decode_input(
                target_mode,
                payload,
                width_bytes=default_width if target_mode in ("bits", "hex", "decimal", "bytes") else None,
                little_endian=default_le,
            )
            print_conversions(data, target_mode, little_endian=le_used)
        except ValueError as err:
            print(f"[Error] {err}\n", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="bhdbu-dec",
        description="Decode and convert between Bits, Hex, Decimal, Bytes, ASCII, UTF-8, and UTF-16LE.",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=list(DECODERS.keys()),
        help="Start directly in this input format (or decode a one-shot/piped value).",
    )
    parser.add_argument(
        "-s",
        "--signed",
        action="store_true",
        help="Treat decimal input as negative signed two's complement (e.g. bhdbu-dec -s 35 -> -35).",
    )
    parser.add_argument(
        "-w",
        "--width",
        type=int,
        help="Pad numeric output to fixed register width: 1, 2, 4, 8 (bytes) or 16, 32, 64 (bits).",
    )
    parser.add_argument(
        "-l",
        "--le",
        action="store_true",
        help="Emit/interpret bytes in Little-Endian order (ideal for x86/x86_64/ARM payloads).",
    )
    parser.add_argument(
        "value",
        nargs="?",
        help="Optional value for one-shot conversion (use '-' or pipe stdin when -m/-s is set).",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Write only raw decoded bytes to stdout (requires one-shot or piped value).",
    )
    args = parser.parse_args()

    try:
        width_bytes = _normalize_width(args.width)

        if args.signed:
            if args.mode is not None and args.mode != "decimal":
                raise ValueError("The '-s' / '--signed' modifier can only be used with decimal mode.")
            args.mode = "decimal"

        # Detect piped stdin when no positional value is given (or '-' is passed explicitly)
        one_shot_value = args.value
        if one_shot_value == "-" or (one_shot_value is None and not sys.stdin.isatty() and args.mode is not None):
            piped = sys.stdin.read(MAX_INPUT_CHARS + 1)
            _check_length(piped)
            # Strip trailing newline added by echo/shell for non-text modes
            if args.mode in ("bits", "hex", "decimal", "bytes"):
                piped = piped.strip()
            else:
                piped = piped.rstrip("\r\n")
            one_shot_value = piped

        if one_shot_value is not None:
            mode = args.mode if args.mode else ask_mode()
            data, le_used = decode_input(
                mode,
                one_shot_value,
                negate=args.signed,
                width_bytes=width_bytes,
                little_endian=args.le,
            )
            if args.raw:
                sys.stdout.buffer.write(data)
            else:
                print_conversions(data, mode, little_endian=le_used)
            return

        if args.raw:
            raise ValueError("'--raw' requires a one-shot value or piped stdin with '-m <mode>'.")

        interactive_loop(
            initial_mode=args.mode,
            default_width=width_bytes,
            default_le=args.le,
        )

    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")
        sys.exit(0)
    except ValueError as err:
        print(f"[Error] {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
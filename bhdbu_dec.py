#!/usr/bin/env python3
"""
bhdbu-dec - Interactive Unix CLI decoder for Bits, Hex, Decimal, Bytes, and Unicode/ASCII.
"""

import argparse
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


def _check_length(s: str) -> None:
    if len(s) > MAX_INPUT_CHARS:
        raise ValueError(f"Input exceeds maximum allowed length ({MAX_INPUT_CHARS} characters).")


def _signed_int_to_twos_complement(val: int) -> bytes:
    """Encode a negative integer into the minimal whole-byte two's complement representation."""
    # Example: -1..-128 -> bit_length of (val + 1) is 0..7 -> (0..7 + 8) // 8 = 1 byte
    byte_len = ((val + 1).bit_length() + 8) // 8
    return val.to_bytes(byte_len, byteorder="big", signed=True)


def decode_from_bits(s: str) -> bytes:
    _check_length(s)
    cleaned = "".join(s.split())
    if not cleaned:
        raise ValueError("Empty bit input.")
    if not (set(cleaned) <= {"0", "1"}):
        raise ValueError("Non-binary characters found in bitstream (use only 0 and 1).")
    if len(cleaned) % 8 != 0:
        raise ValueError(f"Must enter complete bytes (multiples of 8 bits; got {len(cleaned)} bits).")
    return int(cleaned, 2).to_bytes(len(cleaned) // 8, byteorder="big")


def decode_from_hex(s: str) -> bytes:
    _check_length(s)
    cleaned = s.strip().replace("0x", "").replace("\\x", "").replace(" ", "")
    if not cleaned:
        raise ValueError("Empty hex input.")
    if len(cleaned) % 2 != 0:
        raise ValueError(f"Must enter an even number of hex digits (got {len(cleaned)}).")
    try:
        return bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError("Invalid hexadecimal characters found.") from exc


def decode_from_decimal(s: str, negate: bool = False) -> bytes:
    _check_length(s)
    tokens = [t.strip() for t in s.replace(",", " ").split() if t.strip()]
    if not tokens:
        raise ValueError("Empty decimal input.")

    # Allow inline '-s <num>' or '--signed <num>' modifier inside interactive mode too
    if tokens[0] in ("-s", "--signed"):
        negate = True
        tokens = tokens[1:]
        if not tokens:
            raise ValueError("Missing decimal value after '-s' / '--signed' modifier.")

    try:
        if len(tokens) == 1:
            val = int(tokens[0], 10)
            if negate:
                if val == 0:
                    return b"\x00"
                val = -abs(val)

            if val < 0:
                return _signed_int_to_twos_complement(val)
            if val == 0:
                return b"\x00"
            byte_len = (val.bit_length() + 7) // 8
            return val.to_bytes(byte_len, byteorder="big")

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
        return bytes(out)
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
    return s.encode("utf-16")


DECODERS = {
    "bits": decode_from_bits,
    "hex": decode_from_hex,
    "decimal": decode_from_decimal,
    "bytes": decode_from_escape_bytes,
    "ascii": decode_from_ascii,
    "utf8": decode_from_utf8,
    "utf16": decode_from_utf16,
}


def format_escape_bytes(data: bytes) -> str:
    return "".join(f"\\x{b:02x}" for b in data)


def encode_to_bits(data: bytes) -> str:
    return "".join(f"{b:08b}" for b in data)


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
    # Neutralize terminal control / ANSI escape / invisible formatting characters
    return "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in decoded)


def format_utf16_safe(data: bytes) -> str:
    try:
        decoded = data.decode("utf-16")
    except UnicodeDecodeError:
        return "<invalid UTF-16 sequence>"
    return "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in decoded)


def print_conversions(data: bytes, mode: str) -> None:
    bits_out = encode_to_bits(data)
    hex_out = data.hex()
    escaped_out = format_escape_bytes(data)
    dec_bytes_out = format_decimal_bytes(data)
    dec_int_out = int.from_bytes(data, byteorder="big")
    ascii_out = format_ascii_safe(data)
    utf8_out = format_utf8_safe(data)
    utf16_out = format_utf16_safe(data)

    bit_width = len(data) * 8
    signed_int_out = dec_int_out - (1 << bit_width) if (data[0] & 0x80) else dec_int_out

    try:
        dec_uint_str = str(dec_int_out)
        dec_sint_str = str(signed_int_out)
    except ValueError:
        dec_uint_str = "<integer exceeds Python safe digit conversion limit>"
        dec_sint_str = "<integer exceeds Python safe digit conversion limit>"

    # Output strictly follows the B-H-D-B-U order ([1] bits -> [7] utf16)
    print(f"\n--- Results ({len(data)} byte{'s' if len(data) != 1 else ''}) ---")
    if mode != "bits":
        print(f"Bits:             {bits_out}")
    if mode != "hex":
        print(f"Hex:              {hex_out}")

    # Always show unsigned & two's complement decimal readings (crucial even in decimal mode!)
    if mode != "decimal":
        print(f"Decimal (bytes):  {dec_bytes_out}")
    print(f"Decimal (uint):   {dec_uint_str}")
    print(f"Decimal (2's c):  {dec_sint_str}")

    if mode != "bytes":
        print(f'Python bytes:     b"{escaped_out}"')
        print(f"Shell printf:     printf '{escaped_out}'")
    if mode != "ascii":
        print(f"ASCII:            {ascii_out}")
    if mode != "utf8":
        print(f"UTF-8:            {utf8_out}")
    if mode != "utf16":
        print(f"UTF-16:           {utf16_out}")
    print()


def ask_mode() -> str:
    modes = {
        "1": "bits", "b": "bits", "bits": "bits",
        "2": "hex", "h": "hex", "hex": "hex",
        "3": "decimal", "d": "decimal", "dec": "decimal", "decimal": "decimal",
        "4": "bytes", "e": "bytes", "bytes": "bytes",
        "5": "ascii", "a": "ascii", "ascii": "ascii",
        "6": "utf8", "u": "utf8", "u8": "utf8", "utf8": "utf8", "utf-8": "utf8",
        "7": "utf16", "u16": "utf16", "utf16": "utf16", "utf-16": "utf16",
    }
    print("\nSelect input format:")
    print("  [1] bits    (e.g. 11100010 or 01000001 01000010)")
    print("  [2] hex     (e.g. deadbeef or 0xe4 or \\xe4\\xed)")
    print("  [3] decimal (e.g. 133, -s 35, -35, or 228 237 128)")
    print("  [4] bytes   (e.g. \\xe4\\xed\\x80\\x82 or b'\\xe2')")
    print("  [5] ascii   (e.g. hello or password)")
    print("  [6] utf8    (e.g. Unicode text or emoji)")
    print("  [7] utf16   (e.g. text to encode as UTF-16 with BOM)")
    print("  (Type 'exit' or press Ctrl+C to quit)")

    while True:
        choice = input("Choice [1-7]: ").strip().lower()
        if choice == "exit":
            sys.exit(0)
        if choice in modes:
            return modes[choice]
        print("Invalid choice. Enter 1-7, format name, or 'exit'.")


def interactive_loop(initial_mode: str | None = None) -> None:
    mode = initial_mode if initial_mode else ask_mode()

    while True:
        if mode == "decimal":
            prompt = (
                "Enter [DECIMAL] value (prefix '-s ' or '-' for signed negative, "
                "'change' to switch, 'exit' to quit): "
            )
        else:
            prompt = f"Enter [{mode.upper()}] value ('change' to switch format, 'exit' to quit): "

        raw_input = input(prompt)
        cmd = raw_input.strip().lower()

        if cmd == "exit":
            break
        if cmd == "change":
            mode = ask_mode()
            continue
        if not raw_input.strip():
            continue

        try:
            data = DECODERS[mode](raw_input)
            print_conversions(data, mode)
        except ValueError as err:
            print(f"[Error] {err}\n", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="bhdbu-dec",
        description="Decode and convert between Bits, Hex, Decimal, Bytes, ASCII, UTF-8, and UTF-16.",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=list(DECODERS.keys()),
        help="Start directly in this input format (or decode a one-shot value if provided).",
    )
    parser.add_argument(
        "-s",
        "--signed",
        action="store_true",
        help="Treat the decimal input value as a negative signed (two's complement) integer (e.g. bhdbu-dec -s 35 -> -35).",
    )
    parser.add_argument(
        "value",
        nargs="?",
        help="Optional value for one-shot non-interactive conversion.",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Write only raw decoded bytes to stdout (requires one-shot value, useful for pipes).",
    )
    args = parser.parse_args()

    try:
        if args.signed:
            if args.mode is not None and args.mode != "decimal":
                raise ValueError("The '-s' / '--signed' modifier can only be used with decimal mode.")
            args.mode = "decimal"

        if args.value is not None:
            mode = args.mode if args.mode else ask_mode()
            if mode == "decimal":
                data = decode_from_decimal(args.value, negate=args.signed)
            else:
                data = DECODERS[mode](args.value)

            if args.raw:
                sys.stdout.buffer.write(data)
            else:
                print_conversions(data, mode)
            return

        interactive_loop(initial_mode=args.mode)

    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")
        sys.exit(0)
    except ValueError as err:
        print(f"[Error] {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
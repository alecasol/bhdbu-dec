# bhdbu-dec

A zero-dependency Unix CLI decoder and converter for **B**its, **H**ex, **D**ecimal (unsigned & two's complement), **B**ytes, and **U**nicode/ASCII (ASCII, UTF-8, UTF-16LE). Built for CTF challenges, binary exploitation, and low-level debugging.

Outputs follow the **B-H-D-B-U** order (`Bits` -> `Hex` -> `Decimal` -> `Bytes / Base64` -> `ASCII / UTF-8 / UTF-16LE`), use subtle TTY-aware ANSI styling (respecting `NO_COLOR` and `--no-color`), and sanitize control/ANSI/Unicode formatting characters (`Cc`, `Cf`, `Zl`, `Zp`).

## Supported Formats

| Mode | Aliases | Example Input | Description |
| :--- | :--- | :--- | :--- |
| `bits` | `1`, `b` | `10000010`, `0b101`, `01000001_01000010` | Binary bitstreams (supports `0b`, `_`, spaces, auto zero-pads to 8-bit boundary) |
| `hex` | `2`, `h` | `deadbeef`, `0xe4`, `de:ad:be:ef`, `\xe4\xed` | Hexadecimal strings (strips `0x`/`\x`, spaces, `:`, `,`, `-`, `_`) |
| `decimal` | `3`, `d`, `dec` | `133`, `-s 35`, `-35 -w 4 -l`, `228 237 128` | Unsigned or signed (two's complement) integers, or byte lists (-128 to 255) |
| `bytes` | `4`, `e` | `\xe4\xed\x80\x82` or `b'\xe2'` | Python-style / C-style escaped byte sequences |
| `ascii` | `5`, `a` | `hello` | Single-byte ASCII / Latin-1 text |
| `utf8` | `6`, `u`, `u8` | `hello 💥` | UTF-8 encoded Unicode text |
| `utf16` | `7`, `u16` | `hello` | Clean UTF-16LE encoded text (no unwanted BOM prepended) |

## Installation

Requires **Python 3.10+**.

### Option 1: via `pipx` (Recommended on macOS & Linux)

```bash
brew install pipx && pipx ensurepath   # macOS
pipx install git+[https://github.com/alecasol/bhdbu-dec.git](https://github.com/alecasol/bhdbu-dec.git)
```

Update or uninstall later:
```bash
pipx upgrade bhdbu-dec
pipx uninstall bhdbu-dec
```

### Option 2: Standalone script via `curl`

```bash
sudo curl -fsSL [https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py](https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py) -o /usr/local/bin/bhdbu-dec
sudo chmod +x /usr/local/bin/bhdbu-dec
```

## Usage

### Interactive Mode (REPL) & Fast-Switch
```bash
bhdbu-dec
```

- **Context tags:** active `-w` and `-l` options appear in the prompt (e.g. `[DECIMAL w=4B LE]`).
- **Fast-switch:** type `:h`, `:b`, `:d`, `:e`, `:a`, `:u8`, or `:u16` to switch mode, or `:h deadbeef` for a one-off decode.
- **Disable colors:** pass `--no-color` or export `NO_COLOR=1`.

### Multi-Byte Output & Modifiers
```bash
bhdbu-dec -m hex deadbeef
bhdbu-dec -s 35 -w 4 -l
bhdbu-dec -m hex 1b5b33316d4841434b1b5b306d --no-color
```

### Unix Pipes (`stdin` & `--raw` `stdout`)
```bash
echo "de:ad:be:ef" | bhdbu-dec -m hex
bhdbu-dec -s 35 -w 4 -l --raw | ./target_binary
```
# bhdbu-dec

A zero-dependency Unix CLI decoder and converter for **B**its, **H**ex, **D**ecimal (unsigned & two's complement), **B**ytes, and **U**nicode/ASCII (ASCII, UTF-8, UTF-16LE). Built for CTF challenges, binary exploitation, and low-level debugging.

Outputs follow the **B-H-D-B-U** order (`Bits` -> `Hex` -> `Decimal` -> `Bytes / Base64` -> `ASCII / UTF-8 / UTF-16LE`) and sanitize non-printable terminal control/ANSI escape sequences for safe inspection of untrusted payloads.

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

**1. Install `pipx` (if you don't have it yet):**

- **macOS (Homebrew):**
  ```bash
  brew install pipx
  pipx ensurepath
  ```
- **Ubuntu / Debian / Kali:**
  ```bash
  sudo apt update && sudo apt install -y pipx
  pipx ensurepath
  ```
- **Arch Linux:**
  ```bash
  sudo pacman -S python-pipx
  pipx ensurepath
  ```

*(Restart your terminal or run `source ~/.zshrc` / `source ~/.bashrc` after `pipx ensurepath`).*

**2. Install `bhdbu-dec` from GitHub:**
```bash
pipx install git+[https://github.com/alecasol/bhdbu-dec.git](https://github.com/alecasol/bhdbu-dec.git)
```

To update or uninstall later:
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
Run `bhdbu-dec` with no arguments to enter interactive mode:

```bash
bhdbu-dec
```

- **Fast-switch commands:** at any prompt, type `:h`, `:b`, `:d`, `:e`, `:a`, `:u8`, or `:u16` to switch mode immediately, or pass a value inline (e.g. `:h deadbeef` or `:b 10000010`) for a one-off decode without leaving your current mode.
- **Inline decimal modifiers:** in `[DECIMAL]` mode you can combine `-s` (signed negative), `-w <width>` (`1, 2, 4, 8` bytes or `16, 32, 64` bits), and `-l` (Little-Endian), e.g. `-s 35 -w 4 -l`.
- **`change` / `exit`**: open the full mode menu or quit cleanly.

### Multi-Byte Output (Separate Compact & Grouped Bit Lines + Little-Endian)
```bash
bhdbu-dec -m hex deadbeef
```

```text
--- Results (4 bytes) ---
Bits (compact):   11011110101011011011111011101111
Bits (grouped):   11011110 10101101 10111110 11101111
Hex (LE bytes):   efbeadde
Decimal (bytes):  222 173 190 239
Decimal (uint):   3735928559
Decimal (2's c):  -559038737
Python bytes:     b"\xde\xad\xbe\xef"
Python bytes LE:  b"\xef\xbe\xad\xde"
Shell printf:     printf '\xde\xad\xbe\xef'
Base64:           3q2+7w==
ASCII:            <0xde><0xad><0xbe><0xef>
UTF-8:            <invalid UTF-8 sequence>
UTF-16LE:         귞ﯾ
```

### Signed Two's Complement, Register Width (`-w`), and Little-Endian (`-l`)
Encode `-35` as a single byte, or pad it to a 32-bit (4-byte) Little-Endian register payload:

```bash
bhdbu-dec -s 35
bhdbu-dec -s 35 -w 4 -l
```

### Unix Pipes (`stdin` & `--raw` `stdout`)
Read values directly from `stdin` pipes and/or emit raw bytes to `stdout` with `--raw`:

```bash
echo "de:ad:be:ef" | bhdbu-dec -m hex
bhdbu-dec -s 35 -w 4 -l --raw | ./target_binary
bhdbu-dec -m hex deadbeef -l --raw | ./target_binary
```
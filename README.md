# bhdbu-dec

A zero-dependency Unix CLI decoder and converter for **B**its, **H**ex, **D**ecimal (unsigned & two's complement), **B**ytes, and **U**nicode/ASCII (ASCII, UTF-8, UTF-16). Built for CTF challenges, binary exploitation, and low-level debugging.

Outputs follow the **B-H-D-B-U** order (`Bits` -> `Hex` -> `Decimal` -> `Bytes` -> `ASCII / UTF-8 / UTF-16`) and sanitize non-printable terminal control/ANSI escape sequences for safer inspection of untrusted payloads.

## Supported Formats

| Mode | Aliases | Example Input | Description |
| :--- | :--- | :--- | :--- |
| `bits` | `1`, `b` | `01100011` or `01000001 01000010` | Binary bitstreams (multiples of 8 bits) |
| `hex` | `2`, `h` | `deadbeef`, `0xe4`, `\xe4\xed` | Hexadecimal strings (with or without prefixes/spaces) |
| `decimal` | `3`, `d`, `dec` | `133`, `-s 35`, `-35`, or `228 237 128` | Unsigned or signed (two's complement) integers, or space/comma-separated bytes (-128 to 255) |
| `bytes` | `4`, `e` | `\xe4\xed\x80\x82` or `b'\xe2'` | Python-style / C-style escaped byte sequences |
| `ascii` | `5`, `a` | `hello` | Single-byte ASCII / Latin-1 text |
| `utf8` | `6`, `u`, `u8` | `hello 💥` | UTF-8 encoded Unicode text |
| `utf16` | `7`, `u16` | `hello` | UTF-16 encoded text (with BOM) |

## Installation

Requires **Python 3.10+**.

### Option 1: via `pipx` (Recommended on macOS & Linux)

`pipx` installs Python CLI tools in isolated environments while making them globally available in your shell.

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

*(Restart your terminal or run `source ~/.zshrc` / `source ~/.bashrc` after running `pipx ensurepath` so `~/.local/bin` is loaded in your `PATH`).*

**2. Install `bhdbu-dec` directly from GitHub:**
```bash
pipx install git+[https://github.com/alecasol/bhdbu-dec.git](https://github.com/alecasol/bhdbu-dec.git)
```

To update or uninstall later:
```bash
pipx upgrade bhdbu-dec
pipx uninstall bhdbu-dec
```

### Option 2: Standalone script via `curl` (No `pipx` required)

Since `bhdbu-dec` uses only the Python standard library, you can download the executable directly into `/usr/local/bin`:

```bash
sudo curl -fsSL [https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py](https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py) -o /usr/local/bin/bhdbu-dec
sudo chmod +x /usr/local/bin/bhdbu-dec
```

## Usage

### Interactive Mode (REPL)
Run `bhdbu-dec` with no arguments to choose an input format and decode values continuously:

```bash
bhdbu-dec
```

- **Continuous prompt:** keeps expecting the active format (`Enter [BITS] value...`) after every conversion.
- **Signed (two's complement) decimals:** in `[DECIMAL]` mode, enter `-s 35` or `-35` to decode `-35` in two's complement, while positive inputs like `133` display both `uint` (`133`) and `2's c` (`-123`).
- **`change`**: type `change` at the prompt to switch to a different input format.
- **`exit` / `Ctrl+C`**: exit cleanly.

Jump directly into a specific interactive mode with `-m`:
```bash
bhdbu-dec -m decimal
```

### Signed Modifier (`-s` / `--signed`) & One-Shot Mode
Use `-s` (`--signed`) on the command line to evaluate a negative two's complement decimal without shell dash-parsing issues (`-s 35` evaluates `-35`):

```bash
bhdbu-dec -s 35
```

Output:
```text
--- Results (1 byte) ---
Bits:             11011101
Hex:              dd
Decimal (uint):   221
Decimal (2's c):  -35
Python bytes:     b"\xdd"
Shell printf:     printf '\xdd'
ASCII:            <0xdd>
UTF-8:            <invalid UTF-8 sequence>
UTF-16:           <invalid UTF-16 sequence>
```

### Unix Pipe Mode (`--raw`)
Decode a single value non-interactively and pass `--raw` to write raw decoded bytes directly to `stdout`:

```bash
bhdbu-dec -m bits 01100011
bhdbu-dec -s 35 --raw | ./target_binary
bhdbu-dec -m hex deadbeef --raw | ./target_binary
```
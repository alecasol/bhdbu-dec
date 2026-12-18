# bhdbu-dec

A zero-dependency Unix CLI decoder and converter for **B**its, **H**ex, **D**ecimal (unsigned & two's complement), **B**ytes, and **U**nicode/ASCII (ASCII, UTF-8, UTF-16). Built for CTF challenges, binary exploitation, and low-level debugging.

## Installation

### Option 1: via `pipx` (recommended on Linux / macOS)
```bash
pipx install git+[https://github.com/alecasol/bhdbu-dec.git](https://github.com/alecasol/bhdbu-dec.git)
```

### Option 2: standalone binary via `curl`
```bash
sudo curl -fsSL [https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py](https://raw.githubusercontent.com/alecasol/bhdbu-dec/main/bhdbu_dec.py) -o /usr/local/bin/bhdbu-dec
sudo chmod +x /usr/local/bin/bhdbu-dec
```

## Usage

### Interactive Mode
Run `bhdbu-dec` with no arguments to pick an input format and decode values continuously:

```bash
bhdbu-dec
```

- **Continuous prompt:** keeps expecting the active format (e.g. `Enter [BITS] value...`) after each conversion.
- **`change`**: type `change` at the prompt to return to the format selection menu.
- **`exit` / `Ctrl+C`**: quit the program cleanly.

Start directly in a specific interactive format with `-m`:
```bash
bhdbu-dec -m hex
```

### One-Shot & Pipe Mode
Convert a single value directly from the command line, or emit raw decoded bytes (`--raw`) into another program:

```bash
bhdbu-dec -m bits 01100011
bhdbu-dec -m hex deadbeef --raw | ./target_binary
```
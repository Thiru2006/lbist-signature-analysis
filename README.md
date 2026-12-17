# Logic BIST and signature aliasing

A SystemVerilog controller applies a reproducible pattern sequence to a
two-bit ripple-carry adder. Two multiple-input signature registers compress
the same three-bit output stream. The experiment measures which modeled
faults remain visible when the test stops.

## A wrong response can produce a passing signature

At sample 7, with the low sum output stuck at one, the faulty adder
returns 5 and the healthy adder returns 4. Both four-bit signatures are
0x8. The eight-bit signatures are 0x44 and 0x57. A separate seven-sample
RTL run checks both hardware pass/fail decisions on the done edge.

![Healthy and faulty traces for the seven-clock run](results/alias.svg)

## Full-period campaign

The 8-bit pattern generator starts at 0x01, shifts left, and inserts the
parity of state AND 0xB8 into bit zero. Its low five bits drive the adder.
The run visits all 255 nonzero states and all 32 legal adder inputs.

Both signature registers start at zero. Each sampling edge multiplies the
previous signature by x, reduces it modulo the selected polynomial, and
XORs the three response bits into the low three positions. Polynomial
encodings including the leading term are 0x13 and 0x11D.

| Observation at 255 samples | Detected out of 22 |
|---|---:|
| Raw output differed on at least one sample | 21 |
| Final four-bit signature differed | 19 |
| Final eight-bit signature differed | 21 |

The four-bit aliases at sample 255 are s0/SA0 and s0/SA1. The redundant
extra/SA0 fault produces the healthy raw response throughout. The raw
coverage curve accumulates every mismatch seen so far. Each signature
curve counts the faults detectable if the test stops on that sample.

![Raw and signature detection versus stop length](results/coverage.svg)

## Controller timing

An idle controller accepts start with a length from 1 through 255 and
captures the supplied golden signatures. Sampling starts on the following
rising edge. On the final sampling edge the controller compares the
updated signatures, pulses done and drops busy. Flags hold until reset
or the next accepted start. Reset is synchronous and active high.

## Verification and reproduction

Run `make verify` using Python 3.10+, Matplotlib, Icarus Verilog, GNU
Make and Yosys. The Python model checks the stimulus, adder response,
both signatures, busy, done and both failure flags in each sample record.
The 255-clock run covers a healthy circuit and 22 single stuck-at faults.
The short replay generates `build/alias.vcd` for GTKWave.

- [Aggregate coverage at each stop](results/coverage.csv)
- [Per-fault decisions at every stop](results/faults.csv)
- [Seven-clock trace values](results/alias.csv)

Yosys synthesizes one healthy integrated design with both signature
registers. The 23 campaign instances belong to the simulation testbench.
The adder and fault-site definitions come from the
[A3 ATPG project](https://github.com/Thiru2006/sat-atpg-compaction).

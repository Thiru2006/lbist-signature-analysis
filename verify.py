"""Verify the RTL traces and measure signature aliasing at each stop length."""
import csv
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

sites = "p0 g0 t0 c1 s0 p1 g1 t1 s1 extra cout".split()
build, out = Path("build"), Path("results")
for directory in (build, out):
    directory.mkdir(exist_ok=True)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def response(x, case):
    a, b, carry = x >> 3, (x >> 1) & 3, x & 1
    if case == 0:
        return a + b + carry

    site, stuck = divmod(case - 1, 2)

    def gate(index, value):
        return stuck if index == site else value

    result = 0
    for bit in range(2):
        u, v = (a >> bit) & 1, (b >> bit) & 1
        base = 5 * bit
        p = gate(base, u ^ v)
        g = gate(base + 1, u & v)
        t = gate(base + 2, p & carry)
        if bit == 0:
            result = gate(4, p ^ carry)
            carry = gate(3, g | t)
        else:
            result |= gate(8, p ^ carry) << 1
            carry = gate(10, g | t | gate(9, g & carry))
    return result | (carry << 2)


def fold(signature, value, degree, polynomial):
    shifted = signature << 1
    if shifted & (1 << degree):
        shifted ^= polynomial
    return shifted ^ value


def advance(state):
    feedback = (state & 0xb8).bit_count() % 2
    return ((state << 1) & 255) | feedback


def reference(length):
    state, sig4, sig8 = 1, 0, 0
    for _ in range(length):
        value = response(state & 31, 0)
        sig4 = fold(sig4, value, 4, 0x13)
        sig8 = fold(sig8, value, 8, 0x11d)
        state = advance(state)
    return sig4, sig8


def run(length, wave=False):
    golden4, golden8 = reference(length)
    args = ["vvp", "build/test", f"+N={length}",
            f"+G4={golden4:x}", f"+G8={golden8:x}"]
    log = subprocess.check_output(args + (["+wave"] if wave else []), text=True)
    traces = [[] for _ in range(23)]
    states = [1] * 23

    for line in log.splitlines():
        if not line.startswith("R "):
            continue
        _, case_text, tick_text, *fields = line.split()
        case, tick = int(case_text), int(tick_text)
        state, value, s4, s8, busy, done, f4, f8 = [int(v, 16) for v in fields]
        prev4, prev8 = traces[case][-1][1:] if traces[case] else (0, 0)
        final = tick == length

        expected = (states[case], response(states[case] & 31, case))
        check(tick == len(traces[case]) + 1 and (state, value) == expected, line)
        check((s4, s8) == (fold(prev4, value, 4, 0x13),
                           fold(prev8, value, 8, 0x11d)), line)
        check((busy, done, f4, f8) ==
              (not final, final, final and s4 != golden4,
               final and s8 != golden8), line)

        states[case] = advance(state)
        traces[case].append((value, s4, s8))

    check(all(len(t) == length for t in traces), "Incomplete RTL traces")
    return traces


def table(name, header, rows):
    with (out / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def save(fig, name):
    fig.tight_layout()
    for ext in ("svg", "png"):
        path = out / f"{name}.{ext}"
        fig.savefig(path, dpi=160, metadata={"Date": None})
        if ext == "svg":
            lines = path.read_bytes().splitlines()
            path.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")
            ElementTree.parse(path)
        else:
            with Image.open(path) as image:
                image.verify()
    plt.close(fig)


subprocess.run(["iverilog", "-g2012", "-s", "campaign", "-o", "build/test",
                "rtl/adder.sv", "rtl/lbist.sv", "tb/campaign.sv"], check=True)

states = [1]
for _ in range(254):
    states.append(advance(states[-1]))
check(len(set(states)) == 255 and advance(states[-1]) == 1, "LFSR period")
check(len({s & 31 for s in states}) == 32, "Adder input coverage")

traces = run(255)
sample = None
seen = set()
coverage, details = [], []

for i, healthy in enumerate(traces[0]):
    detected4 = detected8 = 0
    for case in range(1, 23):
        value, s4, s8 = traces[case][i]
        if value != healthy[0]:
            seen.add(case)
        diff4, diff8 = s4 != healthy[1], s8 != healthy[2]
        detected4 += diff4
        detected8 += diff8
        name = f"{sites[(case-1)//2]}/SA{(case-1)%2}"
        details.append((i+1, name, int(case in seen), int(diff4), int(diff8)))

        if sample is None and case in seen and not diff4 and diff8:
            sample = (i+1, case, name)

    coverage.append((i+1, len(seen), detected4, detected8))

check(set(range(1, 23)) - seen == {19}, "Expected only extra/SA0 to be unobservable")
check(coverage[-1] == (255, 21, 19, 21), "Final coverage changed")
check(sample is not None, "No four-bit alias found")

length, case, name = sample
short = run(length, wave=True)
check(short[case] == traces[case][:length], "Short-run replay")

table("coverage.csv", ["clocks", "raw_ever", "misr4", "misr8"], coverage)
table("faults.csv", ["clocks", "fault", "raw_ever", "misr4_detects", "misr8_detects"],
      details)
table("alias.csv", ["clock", "healthy_y", "fault_y", "healthy4", "fault4",
                    "healthy8", "fault8"],
      [(i+1, h[0], f[0], h[1], f[1], h[2], f[2])
       for i, (h, f) in enumerate(zip(short[0], short[case]))])

plt.rcParams["svg.hashsalt"] = "adder-lbist"
fig, ax = plt.subplots(figsize=(10, 4.5))
for col, label in enumerate(
    ["Raw output (ever differed)", "4-bit signature", "8-bit signature"], 1
):
    ax.step(range(1, 256), [r[col] for r in coverage], where="post", label=label)
ax.set(xlabel="Responses sampled before stopping", ylabel="Faults detected (of 22)",
       title="Fault detection depends on the stopping clock")
ax.legend()
save(fig, "coverage")

fig, axes = plt.subplots(3, 1, figsize=(9, 6), sharex=True)
for col, (ax, label) in enumerate(zip(axes, ["Adder response", "4-bit signature",
                                              "8-bit signature"])):
    for trace, caption, style in [(short[0], "Healthy", "o-"),
                                  (short[case], name, "x--")]:
        ax.plot(range(1, length+1), [row[col] for row in trace], style,
                drawstyle="steps-post", label=caption)
    ax.set_ylabel(label)
axes[0].legend()
axes[-1].set_xlabel("Sample clock")
fig.suptitle(f"{name} at clock {length}: 4-bit alias, 8-bit detection")
save(fig, "alias")

print("PASS: 255 distinct states, all 32 adder inputs, 5865 checked full-run RTL samples")
print("Clock 255 (clock, raw, MISR4, MISR8):", coverage[-1])
print("Golden signatures (4-bit, 8-bit), decimal:", reference(255))
print("Replayed alias at done:", name, "clock", length)
print("Final (response, sig4, sig8), decimal:",
      "healthy", short[0][-1], "faulty", short[case][-1])
print("PASS: three CSVs, two PNGs, two SVGs")

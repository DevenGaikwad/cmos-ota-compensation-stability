"""Draw original system and circuit diagrams from the documented core topology."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle


def draw_architecture(out):
    fig, ax = plt.subplots(figsize=(9.2, 2.7))
    ax.set(xlim=(0, 12), ylim=(0, 4))
    ax.axis("off")

    def block(x, y, w, h, label):
        ax.add_patch(Rectangle((x, y), w, h, ec="0.1", fc="0.96", lw=1.2))
        ax.text(x+w/2, y+h/2, label, va="center", ha="center", fontsize=10)

    def arrow(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, lw=1.15, color="0.15"))

    block(1.8, 1.58, 2.65, 1.27, "Differential stage\nM1–M5")
    block(5.6, 1.58, 2.65, 1.27, "Common-source stage\nM6–M7")
    block(9.44, 1.58, 1.82, 1.27, "Capacitive\nload $C_L$")
    arrow((.35, 2.44), (1.8, 2.44))
    arrow((4.45, 2.24), (5.6, 2.24))
    arrow((8.25, 2.24), (9.44, 2.24))
    ax.text(.35, 2.67, "Sensor command", ha="left", fontsize=9)
    ax.text(4.87, 2.47, "X", ha="center", fontsize=10)
    ax.text(8.83, 2.47, "OUT", ha="center", fontsize=10)
    ax.plot([4.92, 4.92, 8.85, 8.85], [2.24, 3.55, 3.55, 2.24], "k", lw=1.1)
    ax.text(6.89, 3.66, "Miller $C_c$ or series $R_z$–$C_c$", ha="center", fontsize=10)
    ax.plot([8.85, 8.85, 1.25, 1.25], [2.24, .54, .54, 1.91], "k", lw=1.1)
    arrow((1.25, 1.91), (1.8, 1.91))
    ax.text(5, .16, "Unity feedback to INN   ·   series probe inserted here for the AL08 replay",
            ha="center", fontsize=9)
    ax.plot([4.92, 8.85], [2.24, 2.24], "ko", markersize=3.5, ls="")
    fig.savefig(out, dpi=210, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_circuit(out):
    fig, ax = plt.subplots(figsize=(9.2, 5.1))
    ax.set(xlim=(0, 12.6), ylim=(0, 7.05), aspect="equal")
    ax.axis("off")

    def wire(*points, width=1.25):
        x, y = zip(*points)
        ax.plot(x, y, "k", lw=width, solid_capstyle="round")

    def dot(x, y):
        ax.plot(x, y, "ko", ms=3.6)

    def label(x, y, text, align="left", size=9.9):
        ax.text(x, y, text, va="center", ha=align, fontsize=size)

    def transistor(x, y, name, pmos=False, right=False):
        facing = 1 if right else -1
        gate_x = x + facing * .55
        wire((x, y+.68), (x, y+.25))
        wire((x, y-.68), (x, y-.25))
        displacement = facing * .10
        wire((x, y+.25), (x+displacement, y+.25))
        wire((x, y-.25), (x+displacement, y-.25))
        wire((x+displacement, y+.27), (x+displacement, y-.27))
        gate_plate = x + facing * .23
        wire((gate_plate, y-.255), (gate_plate, y+.255))
        if pmos:
            ax.add_patch(plt.Circle((x+facing*.30, y), .06, facecolor="white", edgecolor="black", lw=1.1))
            inner_gate = x+facing*.36
        else:
            inner_gate = gate_plate
        wire((gate_x, y), (inner_gate, y))
        label(x - facing * .18, y+.09, name, "right" if facing > 0 else "left")

    wire((1.3, 6.55), (10.75, 6.55))
    wire((1.3, .57), (11.7, .57))
    label(.50, 6.55, "$V_{DD}$")
    label(.50, .57, "$V_{SS}$")
    transistor(3.05, 5.46, "M3", pmos=True)
    transistor(5.8, 5.46, "M4", pmos=True)
    transistor(3.05, 3.32, "M1")
    transistor(5.8, 3.32, "M2", right=True)
    transistor(4.42, 1.53, "M5")
    transistor(9.65, 5.46, "M7", pmos=True, right=True)
    transistor(9.65, 2.43, "M6")
    for x in (3.05, 5.8, 9.65):
        wire((x, 6.14), (x, 6.55))
        dot(x, 6.55)
    wire((3.05, 4.78), (3.05, 4.0))
    wire((5.8, 4.78), (5.8, 4.0))
    wire((3.05, 4.37), (2.18, 4.37), (2.18, 5.46), (2.5, 5.46))
    wire((3.05, 4.37), (4.72, 4.37), (4.72, 5.46), (5.25, 5.46))
    dot(3.05, 4.37)
    label(3.47, 4.58, "REF")
    wire((.65, 3.32), (2.5, 3.32))
    label(.65, 3.62, "INN (−)")
    wire((6.35, 3.32), (6.8, 3.32))
    label(6.85, 3.32, "INP (+)")
    wire((3.05, 2.64), (3.05, 2.31), (5.8, 2.31), (5.8, 2.64))
    wire((4.42, 2.21), (4.42, 2.31))
    dot(4.42, 2.31)
    label(3.49, 2.14, "TAIL")
    wire((4.42, .85), (4.42, .57))
    wire((3.3, 1.53), (3.87, 1.53))
    label(2.90, 1.53, "BN")
    wire((10.2, 5.46), (10.87, 5.46))
    label(10.94, 5.46, "BP")
    wire((9.65, 1.75), (9.65, .57))
    wire((9.65, 3.11), (9.65, 4.78))
    wire((5.8, 4.37), (7.82, 4.37), (7.82, 2.43), (9.10, 2.43))
    dot(5.8, 4.37)
    dot(7.82, 4.37)
    label(6.56, 4.59, "X")
    wire((9.65, 3.91), (11.7, 3.91))
    dot(9.65, 3.91)
    label(10.72, 4.16, "OUT")
    wire((11.7, 3.91), (11.7, 2.52))
    wire((11.37, 2.52), (12.03, 2.52))
    wire((11.37, 2.36), (12.03, 2.36))
    wire((11.7, 2.36), (11.7, .57))
    label(12.1, 2.45, "$C_L$", size=10)
    wire((7.82, 4.37), (7.82, 4.99), (8.03, 4.99))
    ax.add_patch(Rectangle((8.03, 4.90), .52, .18, ec="black", fc="white", lw=1.15))
    wire((8.55, 4.99), (8.76, 4.99), (8.76, 4.48))
    wire((8.48, 4.48), (9.04, 4.48))
    wire((8.48, 4.32), (9.04, 4.32))
    wire((8.76, 4.32), (8.76, 3.91), (9.65, 3.91))
    label(8.29, 5.29, "$R_z$", "center")
    label(8.28, 4.38, "$C_c$", "center")
    label(8.77, 3.65, "Series branch", "center", 8.5)
    label(7.32, .18, "PMOS wells → VDD. NMOS bulks → VSS. Direct Miller connects X to Cc.", "center", 9.4)
    fig.savefig(out, dpi=230, bbox_inches="tight", facecolor="white")
    plt.close(fig)

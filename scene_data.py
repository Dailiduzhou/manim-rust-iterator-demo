# Demo constants — every number below was captured from the real program:
#   $ cargo run -p encourage --example trace_dump   (seed = blake3("demo"))
#   $ encourage demo
# They are hard-coded so the video stays renderable without a Rust toolchain.

SEED_TEXT = "demo"
SEED_U64 = 5332532881415756232

# stage 01/02: theme and structure choice (map, lazy: pulls one word each)
DRAW0 = 0xFD5A30CD49390A4A  # word used for theme, bound 4 -> 2
DRAW1 = 0x17869A22F90B2682  # word used for structure, bound 2 -> 0
THEME, STRUCTURE = 2, 0     # frame index = theme*2 + structure = 4 -> "step.begin"

THEMES = ["body", "rest", "step", "accept"]  # theme 2 = step
# step theme frames: 4 = step.begin (structure 0), 5 = step.credit

# stages 15/16: zip with a fresh RNG word per complete slot, then map/retry
SLOT_WORDS = [(2, 0xADDC95FA11C9D9CB, 1), (3, 0x3D151F3A412AE46A, 0)]
# slot 0 -> rank 1 of [small, manageable] = manageable
# slot 1 -> rank 0 of [at your own pace, to your own rhythm]

# stage 11/12: candidate bank rows (flat_map) and ownership filter (6 of 10 kept)
BANK_ROWS = [
    ("s0", 0, 0, ["small"], "k"),
    ("s0", 0, 1, ["manageable"], "k"),
    ("s0", 1, 0, ["at", "your", "own", "pace"], "r"),
    ("s0", 1, 1, ["to", "your", "own", "rhythm"], "r"),
    ("s0", None, None, [], "b"),  # slot boundary marker
    ("s1", 0, 0, ["small"], "k"),
    ("s1", 0, 1, ["manageable"], "k"),
    ("s1", 1, 0, ["at", "your", "own", "pace"], "k"),
    ("s1", 1, 1, ["to", "your", "own", "rhythm"], "r"),
    ("s1", None, None, [], "b"),
]

# stage 17/18: fragments after choice, then chain appends the suffix
FRAGMENTS = [
    (["take", "one"], "fix0"),
    (["manageable"], "cho0"),
    (["step"], "fix1"),
    (["at", "your", "own", "pace"], "cho1"),
    (["."], "suf"),  # chain adds this from the chosen frame
]

# stage 23/24: fixed-seed shuffle (seed 2) then restore-by-original-position
SHUFFLES = [
    [(1, "one"), (0, "take")],
    [(0, "manageable")],
    [(0, "step")],
    [(0, "at"), (1, "your"), (3, "pace"), (2, "own")],
    [(1, "⏹"), (0, ".")],
]

# stage 26/27: insert rule "step.begin": remove take, insert try
REMOVED_WORD, INSERTED_WORD = "take", "try"

# stage 34: fold accumulation, character by character
FINAL_TEXT = "Try one manageable step at your own pace."

TOTAL_OPS = 34
CONTENT_OPS = 28
TRANSITION_OPS = 6

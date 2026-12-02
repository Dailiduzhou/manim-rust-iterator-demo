"""encourage — Rust 迭代器管线可视化 (ManimCE 0.22, 无声, 30fps, 16:9).

真实数据来源:
    $ encourage demo                      -> Try one manageable step at your own pace.
    $ cargo run -p encourage --example trace_dump
所有 stage 数据来自该程序的真实 trace,数字与程序输出一致。

Render (headless):
    env -u DISPLAY uv run python -m manim render -ql --frame_rate 30 \
        --disable_caching --media_dir media encourage_iterators.py IteratorPipeline

    env -u DISPLAY uv run python -m manim render -qh --frame_rate 30 \
        --format mp4 --media_dir media encourage_iterators.py IteratorPipeline
"""

from manim import (
    AddTextLetterByLetter,
    AnimationGroup,
    Code,
    Create,
    DOWN,
    FadeIn,
    FadeOut,
    MovingCameraScene,
    Rotate,
    SurroundingRectangle,
    Text,
    Transform,
    UP,
    VGroup,
    config,
)
import manimpango

import scene_data as D

# ---------------------------------------------------------------- palette ----
BG = "#14151b"
INK = "#e8eaf2"         # main text
DIM = "#5b6272"         # de-emphasized
FIXED = "#8ab4f8"       # blue:   Fixed slot atoms
CHOICE = "#f8c56a"      # amber:  Choice atoms (drawn from RNG)
SUFFIX = "#9aa7b8"      # grey:   suffix
INSERT = "#7fd1a8"      # green:  editorially inserted
REJECT = "#66546a"      # muted violet: rejected rows
WORD = "#e8eaf2"        # RNG word u64
PUNC = "#b48ead"
RED = "#d5776f"
CYAN = "#8fd3e8"
MAG = "#c586c0"
MAGENTA = "#e28ec2"

FCODE = "#1d1f27"

FPS = 30


def _mono():
    # NOTE: fonts with programming ligatures (JetBrains Maple Mono, JetBrains
    # Mono, Fira Code ...) break manim's Code/Paragraph char<->glyph slicing
    # (-> and >> merge into single glyphs, "pop from empty list" in
    # code_mobject). Prefer the NL (No-Ligature) variants instead.
    avail = set(manimpango.list_fonts())
    for name in ("JetBrainsMonoNL Nerd Font Mono", "JetBrains Mono NL",
                 "Fira Code NL", "Menlo", "Monaco"):
        if name in avail:
            return name
    return "monospace"


def _cjk():
    avail = set(manimpango.list_fonts())
    for name in ("PingFang SC", "Hiragino Sans GB", "Heiti SC", "STHeiti"):
        if name in avail:
            return name
    return "sans-serif"


MONO = _mono()
CJK = _cjk()


def t(text, size=28, color=INK, mono=False, **kw):
    return Text(text, font_size=size, color=color, font=MONO if mono else CJK, **kw)


def atom_color(tag):
    return {"fix0": FIXED, "fix1": FIXED, "cho0": CHOICE, "cho1": CHOICE,
            "suf": SUFFIX, "ins": INSERT, "rej": REJECT}[tag]


def op_chip(num, name):
    """Rounded chip like `17 flat_map`."""
    return Text(f"{num:02d}·{name}", font_size=26, color=CYAN, font=MONO)


def arrow_between(a, b, buff=0.28):
    from manim import Arrow
    return Arrow(a.get_right() + RIGHT * 0.05, b.get_left() + LEFT * 0.05,
                 buff=buff, stroke_width=4, color=DIM, max_tip_length_to_length_ratio=0.12)


from manim import LEFT, RIGHT, RoundedRectangle, UL, UR, PI

# A summary of every operation in the real pipeline, in order.
ALL_OPS = [
    (1, "map", "首词→主题"), (2, "map", "再取词→结构"),
    (3, "flat_map", "展开双语目录"), (4, "filter", "只留目标语言"),
    (5, "flat_map", "展开4主题"), (6, "filter", "只留所选主题"),
    (7, "flat_map", "展开2句式"), (8, "filter", "只留所选句式"),
    (9, "flat_map", "展开语法槽"), (10, "enumerate", "槽位编号"),
    (11, "flat_map", "槽→候选行"), (12, "filter", "按槽归属过滤"),
    (13, "scan", "聚到槽边界为止"), (14, "flatten", "只放行完整组"),
    (15, "zip", "组×随机词"), (16, "map", "在组内采样"),
    (17, "flat_map", "产出词片段"), (18, "chain", "接上句尾"),
    (19, "zip", "×序号"), (20, "map", "去序号"), (21, "map", "包 Once"),
    (22, "flatten", "拆 Once"), (23, "map", "定种子洗牌"), (24, "map", "按原位复原"),
    (25, "flat_map", "片段→词元"), (26, "flat_map", "插入编辑词"),
    (27, "filter", "删原锚点词"), (28, "take_while", "遇句末即止"),
    (29, "enumerate", "输出位置"), (30, "map", "词→文本"),
    (31, "scan", "按前文加空格"), (32, "flat_map", "空格并入流"),
    (33, "scan", "首词大写"), (34, "fold", "拼成句子"),
]


class IteratorPipeline(MovingCameraScene):
    def construct(self):
        self.camera.background_color = BG
        self.intro()
        self.overview()
        self.lazy_rng()
        self.branch_prune()
        self.slot_grouping()
        self.zip_choice()
        self.chain_suffix()
        self.transitions()
        self.revise_and_stop()
        self.text_fold()
        self.outro()

    # ------------------------------------------------------------ helpers ---
    def caption_swap(self, new_caption, hold=0.0):
        if hasattr(self, "caption") and self.caption is not None:
            self.play(FadeOut(self.caption), run_time=6 / FPS)
        self.caption = new_caption
        self.play(FadeIn(self.caption), run_time=6 / FPS)
        if hold:
            self.wait(hold)

    def set_caption(self, text, hold=0.0):
        self.caption_swap(t(text, 27, DIM).to_edge(DOWN, buff=0.36), hold)

    def banner(self, chip, desc=None):
        """Top-left operation banner: returns (group, desc)."""
        group = VGroup()
        chip_m = op_chip(chip[0], chip[1]) if isinstance(chip, tuple) else chip
        group.add(chip_m)
        if desc:
            d = t(desc, 27, DIM).next_to(chip_m, RIGHT, buff=0.35)
            group.add(d)
        group.to_corner(UL, buff=0.4)
        return group

    def show_banner(self, chip, desc=None, run=10 / FPS):
        if hasattr(self, "banner_m") and self.banner_m is not None:
            self.play(FadeOut(self.banner_m), run_time=5 / FPS)
        self.banner_m = self.banner(chip, desc)
        self.play(FadeIn(self.banner_m), run_time=run)
        return self.banner_m

    def word_pill(self, label, color=WORD, h=0.5, fs=24):
        body = RoundedRectangle(corner_radius=h / 2, width=0.9 + 0.19 * len(label),
                                 height=h, fill_color=FCODE, fill_opacity=1,
                                 stroke_color=color, stroke_width=2)
        txt = Text(label, font_size=fs, color=color, font=MONO)
        txt.move_to(body)
        g = VGroup(body, txt)
        g.label = txt
        return g

    # --------------------------------------------------------------- beats ---
    def intro(self):
        self.next_section("intro")
        title = t("encourage", 52, INK, mono=True)
        sub = t("一条 Rust 迭代器链，把一个 u64 种子变成一句温柔的话", 30, DIM)
        sub.next_to(title, DOWN, buff=0.4)
        underline = RoundedRectangle(corner_radius=0.02, width=title.width + 0.5,
                                     height=0.06, fill_color=CYAN, fill_opacity=1,
                                     stroke_width=0).next_to(title, UP, buff=0.22)
        # terminal line: the real CLI
        term = Code(
            code_string="$ encourage demo",
            language="bash", formatter_style="monokai", background="window",
            add_line_numbers=False,
            paragraph_config={"font_size": 30, "font": MONO, "disable_ligatures": False},
        ).shift(DOWN * 1.1)
        out = t("Try one manageable step at your own pace.", 30, INK, mono=True)
        out.next_to(term, DOWN, buff=0.35)

        self.play(FadeIn(title), Create(underline), run_time=12 / FPS)
        self.play(FadeIn(sub), run_time=10 / FPS)
        self.wait(10 / FPS)
        self.play(FadeIn(term), run_time=8 / FPS)
        self.play(AddTextLetterByLetter(out, time_per_char=0.03))
        self.wait(12 / FPS)
        self.intro_mobs = VGroup(title, underline, sub, term, out)
        self.play(FadeOut(self.intro_mobs), run_time=8 / FPS)

    def overview(self):
        self.next_section("overview")
        head = t("34 个迭代器操作，一次驱动整条生成", 34)
        sub = t("28 个内容操作 + 6 个可逆过渡操作", 26, DIM)
        sub.next_to(head, DOWN, buff=0.3)
        self.play(FadeIn(head, shift=UP * 0.2), FadeIn(sub), run_time=10 / FPS)

        # four columns of op chips
        cols = VGroup()
        per = 9
        for c in range(4):
            col = VGroup()
            for num, name, _zh in ALL_OPS[c * per:(c + 1) * per]:
                chip = Text(f"{num:02d} {name}", font_size=22,
                            color=CYAN if num <= 18 or num >= 25 else MAGENTA,
                            font=MONO)
                col.add(chip)
            col.arrange(DOWN, buff=0.16, aligned_edge=LEFT)
            cols.add(col)
        cols.arrange(RIGHT, buff=0.9)
        cols.next_to(sub, DOWN, buff=0.7)

        rng = t("SplitMix64", 24, WORD, mono=True)
        chain_end = t("fold → String", 24, INK, mono=True)

        self.play(FadeIn(cols, lag_ratio=0.05), run_time=30 / FPS)
        self.wait(20 / FPS)
        self.set_caption("同一条链：惰性、单遍、可追溯 —— 每一步都被记录")
        self.wait(20 / FPS)
        self.overview_mobs = VGroup(head, sub, cols)
        self.play(FadeOut(self.overview_mobs), run_time=8 / FPS)
        self.caption and self.play(FadeOut(self.caption), run_time=5 / FPS)
        self.caption = None

    def lazy_rng(self):
        self.next_section("lazy_rng")
        head = t("先看最底层：实现 Iterator 的随机源", 34)
        head.to_edge(UP, buff=0.5)
        sub = t("SplitMix64::next() —— 永不返回 None 的无限迭代器", 25, DIM)
        sub.next_to(head, DOWN, buff=0.25)
        self.play(FadeIn(head), FadeIn(sub), run_time=8 / FPS)

        src = Code(
            code_string=(
                "impl Iterator for SplitMix64 {\n"
                "    type Item = u64;\n"
                "    fn next(&mut self) -> Option<u64> {\n"
                "        self.state = self.state.wrapping_add(GOLDEN);\n"
                "        let mut z = self.state;\n"
                "        z = (z ^ (z >> 30)).wrapping_mul(M1);\n"
                "        z = (z ^ (z >> 27)).wrapping_mul(M2);\n"
                "        Some(z ^ (z >> 31))\n"
                "    }\n"
                "}"
            ),
            language="rust", formatter_style="monokai", background="window",
            add_line_numbers=False,
            paragraph_config={"font_size": 22, "font": MONO, "disable_ligatures": False},
        ).to_edge(LEFT, buff=0.6).shift(DOWN * 0.9)

        self.play(FadeIn(src), run_time=10 / FPS)
        self.wait(10 / FPS)

        # seed pill on the right
        seed_p = self.word_pill(f"seed  {D.SEED_U64}", color=CYAN, h=0.6, fs=22)
        seed_p.to_edge(UP, buff=0.45).shift(RIGHT * 2.2)
        seed_note = t('seed = blake3("demo")', 20, DIM, mono=True)
        seed_note.next_to(seed_p, DOWN, buff=0.2)

        budget = t("Budgeted：最多取 4096 个词", 22, DIM)
        budget.next_to(seed_note, DOWN, buff=0.7)

        self.play(FadeIn(seed_p), FadeIn(seed_note), run_time=8 / FPS)

        # draw words one by one
        words = VGroup()
        prev = seed_p
        word_data = [("draw 0", D.DRAW0), ("draw 1", D.DRAW1),
                     ("draw 2", D.SLOT_WORDS[0][1]), ("draw 3", D.SLOT_WORDS[1][1])]
        for label, value in word_data:
            w = self.word_pill(f"{label}  {value:#016x}", color=WORD, h=0.52, fs=21)
            w.next_to(prev, DOWN, buff=0.34, aligned_edge=LEFT)
            words.add(w)
            prev = w

        self.play(FadeIn(budget), run_time=6 / FPS)
        self.set_caption("迭代器不主动流动 —— 下游要一个，next() 才取一个")
        for w in words:
            self.play(FadeIn(w, shift=RIGHT * 0.4), run_time=7 / FPS)
        self.wait(8 / FPS)
        self.set_caption("整句话只消耗 4 次 draw —— 按需取值", 12 / FPS)

        self.lazy_mobs = VGroup(head, sub, src, seed_p, seed_note, budget, words)
        self.play(FadeOut(self.lazy_mobs), run_time=8 / FPS)

    def branch_prune(self):
        self.next_section("branch_prune")
        head = t("flat_map 展开，filter 修剪", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        # RNG source at left
        rng_p = self.word_pill("SplitMix64", color=CYAN, fs=26)
        rng_p.to_edge(LEFT, buff=0.7).shift(UP * 0.6)
        code_words = VGroup(*[
            self.word_pill(f"{v:#016x}", color=WORD, h=0.46, fs=19)
            for _, v in [("0", D.DRAW0), ("1", D.DRAW1)]
        ]).arrange(DOWN, buff=0.3).next_to(rng_p, DOWN, buff=0.6)

        self.play(FadeIn(rng_p), run_time=8 / FPS)

        # ---- 01 map: theme
        self.show_banner((1, "map"), "首词 → 主题")
        w0 = code_words[0]
        self.play(FadeIn(w0, shift=RIGHT * 0.3), run_time=7 / FPS)
        theme_calc = t(f"word % 4 → 主题 {D.THEME}", 26, INK, mono=True)
        theme_calc.next_to(w0, RIGHT, buff=1.2)
        self.play(FadeIn(theme_calc, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(6 / FPS)

        # ---- 03 flat_map: catalogues
        self.show_banner((3, "flat_map"), "一个值 → 双语目录")
        cat = VGroup(*[self.word_pill(x, color=DIM, h=0.44, fs=22) for x in ["zh", "en"]])
        cat.next_to(theme_calc, RIGHT, buff=0.9)
        arrows = VGroup(*[arrow_between(theme_calc, c) for c in cat])
        self.play(FadeIn(arrows), run_time=6 / FPS)
        self.play(FadeIn(cat, lag_ratio=0.1), run_time=8 / FPS)
        self.wait(6 / FPS)

        # ---- 04 filter: language
        self.show_banner((4, "filter"), "只放行目标语言")
        keep_box = SurroundingRectangle(cat[1], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(keep_box), cat[0].animate.set_opacity(0.25), run_time=9 / FPS)
        self.set_caption("en 通过，zh 被丢弃 —— 2 进 1 出", 10 / FPS)
        self.play(FadeOut(keep_box), FadeOut(cat[0]), run_time=6 / FPS)

        # ---- 05/06 theme grid
        self.show_banner((5, "flat_map"), "目录 → 4 个主题行")
        themes = VGroup(*[self.word_pill(n, color=DIM, h=0.44, fs=22)
                          for n in D.THEMES])
        themes.next_to(cat[1], RIGHT, buff=1.0)
        self.play(FadeIn(themes, lag_ratio=0.08), run_time=10 / FPS)
        self.show_banner((6, "filter"), "只留 draw 0 选中的主题")
        kept_box = SurroundingRectangle(themes[2], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(kept_box),
                  *[themes[i].animate.set_opacity(0.25) for i in (0, 1, 3)],
                  run_time=10 / FPS)
        self.wait(6 / FPS)

        # ---- 07/08 structures
        self.show_banner((7, "flat_map"), "主题 → 2 个句式")
        frames = VGroup(*[self.word_pill(x, color=DIM, h=0.44, fs=21)
                          for x in ["step.begin", "step.credit"]])
        frames.next_to(themes[2], RIGHT, buff=0.9)
        self.play(FadeIn(frames, lag_ratio=0.08), run_time=8 / FPS)
        self.show_banner((8, "filter"), "只留 draw 1 选中的句式")
        w1 = code_words[1]
        self.play(FadeIn(w1, shift=RIGHT * 0.3), run_time=6 / FPS)
        fbox = SurroundingRectangle(frames[0], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(fbox), frames[1].animate.set_opacity(0.25), run_time=9 / FPS)
        self.set_caption("2 + 4 + 2 行里，最后只剩 1 行：step.begin", 10 / FPS)

        self.branch_mobs = VGroup(head, rng_p, code_words, theme_calc, cat[1],
                                  themes, frames, kept_box, fbox, arrows)
        self.play(FadeOut(self.branch_mobs), run_time=8 / FPS)

    def slot_grouping(self):
        self.next_section("slot_grouping")
        head = t("scan 聚组，flatten 只放行完整组", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)
        self.set_caption("候选行长什么样？—— 两槽 × 各 2 候选 + 1 个槽边界")

        # rows as small labels
        rows = VGroup()
        for slot, owner, rank, words, kind in D.BANK_ROWS:
            if kind == "b":
                label = t("‖ 槽边界", 22, SUFFIX, mono=False)
            else:
                text = " ".join(words)
                label = t(f"slot{slot[1]} owner{owner} {text}", 22, DIM, mono=True)
            rows.add(label)
        rows.arrange(DOWN, buff=0.13, aligned_edge=LEFT)
        rows.to_edge(LEFT, buff=0.7).shift(DOWN * 0.35)

        self.show_banner((11, "flat_map"), "槽 → 候选行")
        self.play(FadeIn(rows, lag_ratio=0.05), run_time=24 / FPS)
        self.wait(6 / FPS)

        # 12 filter: ownership
        self.show_banner((12, "filter"), "候选必须属于当前槽")
        kept_idx = [0, 1, 4, 6, 7, 8]
        fade_idx = [2, 3, 5, 9]
        self.play(*[rows[i].animate.set_opacity(0.18) for i in fade_idx], run_time=10 / FPS)
        self.set_caption("10 行中 4 行 owner 不符 → 丢弃", 8 / FPS)

        # 13 scan: highlight group 0 accumulation
        self.show_banner((13, "scan"), "攒到槽边界才吐出一个 Some(组)")
        g0 = SurroundingRectangle(VGroup(rows[0], rows[1], rows[4]),
                                  color=CYAN, buff=0.09, stroke_width=3, corner_radius=0.08)
        self.play(Create(g0), run_time=9 / FPS)
        # 'pending' notes appear per row then a group chip pops out to the right
        group_chip0 = self.word_pill("组0 = [small, manageable]", color=CYAN, fs=22, h=0.5)
        group_chip0.next_to(rows, RIGHT, buff=1.1).align_to(rows[0], UP)
        self.play(FadeIn(group_chip0, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(4 / FPS)
        g1 = SurroundingRectangle(VGroup(rows[6], rows[7], rows[8]),
                                  color=CYAN, buff=0.09, stroke_width=3, corner_radius=0.08)
        self.play(Create(g1), FadeOut(g0), run_time=9 / FPS)
        group_chip1 = self.word_pill("组1 = [at your own pace]", color=CYAN, fs=22, h=0.5)
        group_chip1.next_to(group_chip0, DOWN, buff=0.5, aligned_edge=LEFT)
        self.play(FadeIn(group_chip1, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(4 / FPS)

        # 14 flatten
        self.show_banner((14, "flatten"), "Some(组) → 组")
        chips = VGroup(group_chip0, group_chip1)
        self.play(chips.animate.set_color(INK), run_time=6 / FPS)

        self.set_caption("scan 输出 Option —— flatten 拿掉这层包装", 10 / FPS)

        self.slot_mobs = VGroup(head, rows, chips, g1)
        self.play(FadeOut(self.slot_mobs), run_time=8 / FPS)

    def zip_choice(self):
        self.next_section("zip_choice")
        head = t("zip 配对，map 在组内采样", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        group0 = self.word_pill("[small, manageable]", color=CYAN, fs=24)
        group1 = self.word_pill("[at your own pace, …]", color=CYAN, fs=24)
        groups = VGroup(group0, group1).arrange(DOWN, buff=0.7)
        groups.to_edge(LEFT, buff=0.8).shift(DOWN * 0.4)

        w2 = self.word_pill(f"draw2 {D.SLOT_WORDS[0][1]:#016x}", color=WORD, fs=21, h=0.5)
        w3 = self.word_pill(f"draw3 {D.SLOT_WORDS[1][1]:#016x}", color=WORD, fs=21, h=0.5)
        words = VGroup(w2, w3).arrange(DOWN, buff=1.4)
        words.next_to(groups, RIGHT, buff=2.4).shift(DOWN * 0.1)

        self.show_banner((15, "zip"), "完整组 × 随机词")
        self.play(FadeIn(groups), run_time=8 / FPS)
        self.play(FadeIn(words), run_time=8 / FPS)
        # pairing lines
        pair_arrows = VGroup(
            arrow_between(group0, w2), arrow_between(group1, w3))
        self.play(Create(pair_arrows), run_time=8 / FPS)
        self.set_caption("zip 把每组和下一个随机词锁在一起", 8 / FPS)

        # 16 map: choose within group
        self.show_banner((16, "map"), "word % 组长 → 选中候选")
        pair0 = t(f"{D.SLOT_WORDS[0][1] % 2} → manageable", 26, CHOICE, mono=True)
        pair0.next_to(w2, RIGHT, buff=0.9)
        pair1 = t(f"{D.SLOT_WORDS[1][1] % 2} → pace组", 26, CHOICE, mono=True)
        pair1.next_to(w3, RIGHT, buff=0.9)
        self.play(FadeIn(pair0), run_time=7 / FPS)
        self.play(FadeIn(pair1), run_time=7 / FPS)
        self.set_caption("取模偏置？不 —— 先拒绝采样，再取模", 10 / FPS)

        self.zip_mobs = VGroup(head, groups, words, pair_arrows, pair0, pair1)
        self.play(FadeOut(self.zip_mobs), run_time=8 / FPS)

    def chain_suffix(self):
        self.next_section("chain_suffix")
        head = t("flat_map 造片段，chain 补句尾", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        # fragments row (op17)
        frags = VGroup()
        for words, tag in D.FRAGMENTS[:4]:
            frag = VGroup(*[self.word_pill(w, color=atom_color(tag), h=0.5, fs=23)
                            for w in words]).arrange(RIGHT, buff=0.16)
            frag.tag = tag
            frags.add(frag)
        frags.arrange_in_grid(cols=2, buff=(0.7, 0.6))
        frags.shift(UP * 0.4)

        self.show_banner((17, "flat_map"), "每个选中组 → 前缀 + 所选词")
        self.play(FadeIn(frags, lag_ratio=0.08), run_time=14 / FPS)
        self.set_caption("蓝色 = 固定槽前缀，琥珀 = 随机选中的词", 10 / FPS)

        # 18 chain: suffix slides in from a side track
        suffix = VGroup(*[self.word_pill(w, color=SUFFIX, h=0.5, fs=23)
                          for w in [".", "⏹"]]).arrange(RIGHT, buff=0.16)
        suffix.next_to(frags, DOWN, buff=0.9).align_to(frags, LEFT)
        plus = t("+", 40, DIM).next_to(suffix, LEFT, buff=0.3)

        self.show_banner((18, "chain"), "把句尾接到主流上")
        self.play(FadeIn(plus), FadeIn(suffix, shift=UP * 0.4), run_time=9 / FPS)
        self.wait(4 / FPS)
        # joined: suffix moves to the end of fragment sequence
        joined_label = t("chain 之后：5 个片段依次流动", 24, DIM)
        joined_label.next_to(suffix, DOWN, buff=0.8)
        self.play(FadeIn(joined_label), run_time=7 / FPS)
        self.wait(6 / FPS)

        self.chain_mobs = VGroup(head, frags, suffix, plus, joined_label)
        self.play(FadeOut(self.chain_mobs), run_time=8 / FPS)

    def transitions(self):
        self.next_section("transitions")
        head = t("6 个可逆过渡操作", 36).to_edge(UP, buff=0.5)
        sub = t("zip 序号 → map 去序号 → map 包 Once → flatten 拆开 → map 洗牌 → map 复原", 22, DIM)
        sub.next_to(head, DOWN, buff=0.3)
        self.play(FadeIn(head), FadeIn(sub), run_time=9 / FPS)

        # a single fragment travels through 4 no-op ops
        frag = VGroup(*[self.word_pill(w, color=FIXED, h=0.5, fs=23)
                        for w in ["take", "one"]]).arrange(RIGHT, buff=0.16)
        frag.shift(LEFT * 3.4 + DOWN * 0.6)

        ops_row = VGroup()
        for num, name in [(19, "zip"), (20, "map"), (21, "map"), (22, "flatten")]:
            ops_row.add(Text(f"{num:02d} {name}", font_size=22, color=MAGENTA, font=MONO))
        ops_row.arrange(RIGHT, buff=1.0)
        ops_row.next_to(frag, UP, buff=0.8).shift(RIGHT * 1.4)
        self.play(FadeIn(ops_row, lag_ratio=0.06), run_time=10 / FPS)
        self.play(FadeIn(frag), run_time=7 / FPS)

        ordinal = t("#0", 26, MAG, mono=True).next_to(frag, UP, buff=0.25)
        wrap = SurroundingRectangle(frag, color=MAG, buff=0.12, stroke_width=2.5,
                                    corner_radius=0.1)
        self.set_caption("值没变 —— 包装换来换去：配序号、去序号、包一层、再拆一层")
        # zip: ordinal appears
        self.show_banner((19, "zip"), "× 序号")
        self.play(FadeIn(ordinal), run_time=6 / FPS)
        self.wait(4 / FPS)
        # map: ordinal fades
        self.show_banner((20, "map"), "去序号")
        self.play(FadeOut(ordinal), run_time=6 / FPS)
        # map: wrap
        self.show_banner((21, "map"), "包成 Once")
        self.play(Create(wrap), run_time=7 / FPS)
        self.wait(4 / FPS)
        # flatten: unwrap
        self.show_banner((22, "flatten"), "拆开 Once")
        self.play(FadeOut(wrap), run_time=7 / FPS)
        self.wait(4 / FPS)

        # shuffle / restore with atoms as cards
        cards = VGroup()
        base_words = ["take", "one", "step", "at", "your", "own", "pace", ".", "⏹"]
        for w in base_words:
            card = self.word_pill(w, color=FIXED, h=0.6, fs=24)
            cards.add(card)
        cards.arrange(RIGHT, buff=0.2).shift(DOWN * 0.9)
        labels = VGroup(*[t(str(i), 17, DIM, mono=True) for i in range(len(base_words))])
        for c, lab in zip(cards, labels):
            lab.next_to(c, DOWN, buff=0.08)

        self.show_banner((23, "map"), "固定种子 2 洗牌")
        self.play(FadeOut(frag), FadeIn(cards, lag_ratio=0.04),
                  FadeIn(labels, lag_ratio=0.04), run_time=12 / FPS)
        self.wait(4 / FPS)
        # shuffle: use the recorded permutation for the 4-word group at your own pace
        # (visual: swap positions of cards 4..7 in two steps)
        self.play(
            cards[4].animate.move_to(cards[6].get_center()),
            cards[6].animate.move_to(cards[4].get_center()),
            run_time=8 / FPS)
        self.play(
            cards[5].animate.move_to(cards[7].get_center()),
            cards[7].animate.move_to(cards[5].get_center()),
            run_time=8 / FPS)
        self.set_caption("洗牌不碰主题与选词的随机源 —— 独立种子 2", 8 / FPS)
        self.wait(4 / FPS)

        # restore: sort by original label
        self.show_banner((24, "map"), "按原位复原")
        # animate back: each card returns to sit just above its own index label
        self.play(
            *[c.animate.move_to(lab.get_center() + UP * 0.34)
              for c, lab in zip(cards, labels)],
            run_time=12 / FPS)
        self.set_caption("带原位标签 → 排序即复原，完全可逆", 10 / FPS)

        self.trans_mobs = VGroup(head, sub, ops_row, cards, labels)
        self.play(FadeOut(self.trans_mobs), run_time=8 / FPS)

    def revise_and_stop(self):
        self.next_section("revise_and_stop")
        head = t("编辑与刹车：插一个词，删一个词，到句末就停", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        seq = VGroup(*[self.word_pill(w, color=FIXED, h=0.56, fs=24)
                       for w in ["take", "one", "manageable", "step",
                                 "at", "your", "own", "pace", ".", "⏹"]])
        seq.arrange(RIGHT, buff=0.18).shift(UP * 0.4)

        self.show_banner((25, "flat_map"), "片段 → 单词流")
        self.play(FadeIn(seq, lag_ratio=0.05), run_time=12 / FPS)
        self.wait(4 / FPS)

        # 26 flat_map: insert try before take
        self.show_banner((26, "flat_map"), "规则 step.begin：take → try")
        inserted = self.word_pill("try", color=INSERT, h=0.56, fs=24)
        inserted.next_to(seq[0], UP, buff=0.5)
        rule_note = t("插入 1 词", 21, INSERT).next_to(inserted, RIGHT, buff=0.4)
        self.play(FadeIn(inserted, shift=DOWN * 0.3), FadeIn(rule_note), run_time=8 / FPS)
        # inserted drops into the stream before take
        self.play(inserted.animate.move_to(seq[0].get_center() + UP * 0).next_to(
            seq[0], LEFT, buff=0.18), run_time=8 / FPS)
        seq2 = VGroup(inserted, *seq)
        self.wait(4 / FPS)

        # 27 filter: remove original 'take'
        self.show_banner((27, "filter"), "删掉原锚点词 take")
        strike = SurroundingRectangle(seq[0], color=RED, buff=0.05, stroke_width=3)
        self.play(Create(strike), run_time=7 / FPS)
        self.set_caption("插 1 删 1 —— 编辑被计数，末尾还要断言恰好各 1 次", 10 / FPS)
        self.play(FadeOut(seq[0]), FadeOut(strike), run_time=7 / FPS)

        # 28 take_while: stop at End
        self.show_banner((28, "take_while"), "遇到 ⏹ 立即断流")
        end_pill = seq[-1]
        stop_ring = SurroundingRectangle(end_pill, color=RED, buff=0.08, stroke_width=4)
        self.play(Create(stop_ring), run_time=7 / FPS)
        # gate: everything after End is cut
        after = t("⏹ 之后没有值被伪造", 22, DIM)
        after.next_to(end_pill, DOWN, buff=0.6)
        self.play(FadeIn(after), run_time=7 / FPS)
        self.wait(10 / FPS)

        self.rev_mobs = VGroup(head, seq, inserted, rule_note, after, stop_ring)
        self.play(FadeOut(self.rev_mobs), run_time=8 / FPS)

    def text_fold(self):
        self.next_section("text_fold")
        head = t("文本化，然后 fold 拼句子", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        seq = VGroup(*[self.word_pill(w, color=FIXED, h=0.52, fs=22)
                       for w in ["try", "one", "manageable", "step",
                                 "at", "your", "own", "pace", "."]])
        seq.arrange(RIGHT, buff=0.16).shift(UP * 0.3)
        self.show_banner((30, "map"), "词元 → 文本")
        self.play(FadeIn(seq, lag_ratio=0.05), run_time=10 / FPS)
        self.wait(4 / FPS)

        self.show_banner((31, "scan"), "看过前文 → 决定空格")
        space = t("front space?  ", 22, DIM, mono=True)
        space.next_to(seq, DOWN, buff=0.5)
        # 33 scan capitalize
        cap = seq[0]
        cap_label = t("首词大写 try → Try", 24, CYAN, mono=True)
        cap_label.next_to(space, DOWN, buff=0.4)
        self.show_banner((33, "scan"), "首词大写")
        cap.label.become(t("Try", 22, INK, mono=True).move_to(cap.label))
        self.play(FadeIn(space), run_time=5 / FPS)
        self.play(Transform(cap.label, t("Try", 22, INK, mono=True).move_to(cap.label)),
                  FadeIn(cap_label), run_time=8 / FPS)
        self.set_caption("scan 逐项携带状态：空格、大小写都由「之前发生了什么」决定", 10 / FPS)

        # 34 fold: accumulate
        self.show_banner((34, "fold"), "String 拼接，512 字节上限")
        acc = t("", 34, INK, mono=True)
        acc.to_edge(DOWN, buff=1.1)
        self.play(FadeOut(space), FadeOut(cap_label), run_time=5 / FPS)
        out = t(D.FINAL_TEXT, 34, INK, mono=True).to_edge(DOWN, buff=1.1)
        # fold reveal: replace accumulation with progressively longer prefixes
        chars = len(D.FINAL_TEXT)
        # show a few accumulation steps then full
        steps = [8, 14, 24, chars]
        for n in steps:
            self.play(FadeOut(acc), run_time=4 / FPS)
            acc = t(D.FINAL_TEXT[:n], 34, INK, mono=True).to_edge(DOWN, buff=1.1)
            self.play(FadeIn(acc), run_time=6 / FPS)
        self.wait(6 / FPS)
        # sentence glides to center as the conclusion
        final = t(D.FINAL_TEXT, 40, INK, mono=True)
        self.play(FadeOut(seq), Transform(acc, final.move_to(ORIGIN + UP * 0.4)),
                  run_time=10 / FPS)
        self.set_caption("4 次 draw · 34 个操作 · 一句鼓励", 14 / FPS)

        self.fold_mobs = VGroup(head, seq, acc)
        self.play(FadeOut(self.fold_mobs), run_time=8 / FPS)

    def outro(self):
        self.next_section("outro")
        title = t("Try one manageable step at your own pace.", 42, INK, mono=True)
        seed_line = t(f'seed = blake3("demo") = {D.SEED_U64}', 24, DIM, mono=True)
        seed_line.next_to(title, DOWN, buff=0.5)
        credit = t("LoveLaoJiCLI / encourage · 34-操作 Rust 迭代器管线", 24, DIM)
        credit.next_to(seed_line, DOWN, buff=0.6)
        underline = RoundedRectangle(corner_radius=0.02, width=title.width * 0.7,
                                     height=0.05, fill_color=CYAN, fill_opacity=1,
                                     stroke_width=0).next_to(title, UP, buff=0.25)
        self.play(FadeIn(title), Create(underline), FadeIn(seed_line), FadeIn(credit),
                  run_time=14 / FPS)
        self.wait(30 / FPS)


from manim import ORIGIN

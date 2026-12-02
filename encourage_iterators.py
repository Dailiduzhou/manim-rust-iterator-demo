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

Layout and timing invariants:
- every group is width-checked against config.frame_width before display;
- captions hold at least 1.8s and never share a beat with a banner swap;
- operation banners sit below headings and are cleared between sections;
- pill outlines are sized from the rendered text, not a character-count estimate;
- boxes are created after layout scaling, and shuffled cards return to saved centers.
"""

from manim import (
    AddTextLetterByLetter,
    Code,
    Create,
    DOWN,
    FadeIn,
    FadeOut,
    LEFT,
    MoveAlongPath,
    MovingCameraScene,
    ORIGIN,
    RIGHT,
    RoundedRectangle,
    SurroundingRectangle,
    Text,
    Transform,
    UP,
    VGroup,
    VMobject,
    config,
)
import manimpango

import scene_data as D

# ---------------------------------------------------------------- palette ----
BG = "#14151b"
INK = "#e8eaf2"         # main text
DIM = "#8b95a8"         # secondary text, still legible at 480p
FIXED = "#8ab4f8"       # blue:   Fixed slot atoms
CHOICE = "#f8c56a"      # amber:  Choice atoms (drawn from RNG)
SUFFIX = "#9aa7b8"      # grey:   suffix
INSERT = "#7fd1a8"      # green:  editorially inserted
REJECT = "#66546a"      # muted violet: rejected rows
WORD = "#e8eaf2"        # RNG word u64
PUNC = "#b48ead"
RED = "#d5776f"
CYAN = "#8fd3e8"
MAGENTA = "#e28ec2"
FCODE = "#1d1f27"

FPS = 30
CAPTION_HOLD = 1.8       # minimum settled reading time for every caption
BANNER_HOLD = 0.45       # let an operation name register before the next action


def _mono():
    avail = set(manimpango.list_fonts())
    for name in ("JetBrains Maple Mono", "JetBrains Mono", "Menlo", "Monaco"):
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
    return Text(f"{num:02d} {name}", font_size=26, color=CYAN, font=MONO)


def fit_width(mobj, max_w):
    """Scale a mobject down (never up) so it fits max_w; returns mobj."""
    if mobj.width > max_w:
        mobj.scale_to_fit_width(max_w)
    return mobj


def arrow_between(a, b, buff=0.24):
    from manim import Arrow
    return Arrow(a.get_right() + RIGHT * 0.05, b.get_left() + LEFT * 0.05,
                 buff=buff, stroke_width=4, color=DIM, max_tip_length_to_length_ratio=0.12)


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

FRAME_W = config.frame_width
SAFE_W = FRAME_W - 1.0   # usable width with side margins


class IteratorPipeline(MovingCameraScene):
    def construct(self):
        self.camera.background_color = BG
        self.caption = None
        self.banner_m = None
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
    def caption_swap(self, new_caption, hold=CAPTION_HOLD):
        if self.caption is not None:
            self.play(FadeOut(self.caption), run_time=8 / FPS)
        self.caption = new_caption
        self.play(FadeIn(self.caption), run_time=8 / FPS)
        self.wait(max(hold, CAPTION_HOLD))

    def set_caption(self, text, hold=CAPTION_HOLD):
        caption = t(text, 27, DIM)
        fit_width(caption, SAFE_W)
        caption.to_edge(DOWN, buff=0.36)
        self.caption_swap(caption, hold)

    def clear_caption(self):
        if self.caption is not None:
            self.play(FadeOut(self.caption), run_time=8 / FPS)
            self.caption = None

    def clear_chrome(self):
        mobs = [m for m in (self.banner_m, self.caption) if m is not None]
        if mobs:
            self.play(*[FadeOut(m) for m in mobs], run_time=8 / FPS)
        self.banner_m = None
        self.caption = None

    def banner(self, chip, desc=None):
        """Top-left operation banner, below the section heading."""
        group = VGroup()
        chip_m = op_chip(chip[0], chip[1]) if isinstance(chip, tuple) else chip
        group.add(chip_m)
        if desc:
            d = t(desc, 27, DIM).next_to(chip_m, RIGHT, buff=0.35)
            group.add(d)
        fit_width(group, SAFE_W)
        group.to_corner(UP + LEFT, buff=0.4).shift(DOWN * 0.7)
        return group

    def show_banner(self, chip, desc=None, run=12 / FPS):
        if self.banner_m is not None:
            self.play(FadeOut(self.banner_m), run_time=8 / FPS)
        self.banner_m = self.banner(chip, desc)
        self.play(FadeIn(self.banner_m), run_time=run)
        self.wait(BANNER_HOLD)
        return self.banner_m

    def word_pill(self, label, color=WORD, h=0.5, fs=24):
        txt = Text(str(label), font_size=fs, color=color, font=MONO)
        height = max(h, txt.height + 0.16)
        body = RoundedRectangle(corner_radius=height / 2,
                                 width=txt.width + 0.38,
                                 height=height, fill_color=FCODE, fill_opacity=1,
                                 stroke_color=color, stroke_width=2)
        txt.move_to(body)
        g = VGroup(body, txt)
        g.label = txt
        return g

    def pill_row(self, labels, color=WORD, h=0.5, fs=24, buff=0.16):
        """A single row of pills, auto-scaled to fit the frame width."""
        row = VGroup(*[self.word_pill(l, color=color, h=h, fs=fs) for l in labels])
        row.arrange(RIGHT, buff=buff)
        fit_width(row, SAFE_W)
        return row

    def card_moves_to(self, cards, targets):
        moves = []
        for card, target in zip(cards, targets):
            start = card.get_center().copy()
            delta = target - start
            if abs(delta[0]) < 1e-6 and abs(delta[1]) < 1e-6:
                continue
            lift = 1.3 + 1.1 * (len(moves) % 2)
            path = VMobject()
            path.set_points_as_corners([
                start,
                start + UP * lift,
                target + UP * lift,
                target,
            ])
            moves.append(MoveAlongPath(card, path))
        return moves

    # --------------------------------------------------------------- beats ---
    def intro(self):
        self.next_section("intro")
        title = t("encourage", 52, INK, mono=True)
        sub = t("一条 Rust 迭代器链，把一个 u64 种子变成一句温柔的话", 30, DIM)
        sub.next_to(title, DOWN, buff=0.4)
        underline = RoundedRectangle(corner_radius=0.02, width=title.width + 0.5,
                                     height=0.06, fill_color=CYAN, fill_opacity=1,
                                     stroke_width=0).next_to(title, UP, buff=0.22)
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
        self.wait(0.8)
        self.play(FadeIn(term), run_time=8 / FPS)
        self.play(AddTextLetterByLetter(out, time_per_char=0.04))
        self.wait(1.5)
        self.intro_mobs = VGroup(title, underline, sub, term, out)
        self.play(FadeOut(self.intro_mobs), run_time=8 / FPS)

    def overview(self):
        self.next_section("overview")
        head = t("34 个迭代器操作，一次驱动整条生成", 34).to_edge(UP, buff=0.45)
        sub = t("28 个内容操作 + 6 个可逆过渡操作", 26, DIM)
        sub.next_to(head, DOWN, buff=0.3)
        self.play(FadeIn(head, shift=UP * 0.2), FadeIn(sub), run_time=10 / FPS)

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
        cols.next_to(sub, DOWN, buff=0.5)
        fit_width(cols, SAFE_W)

        self.play(FadeIn(cols, lag_ratio=0.05), run_time=0.8)
        self.wait(1.2)
        self.set_caption("同一条链：惰性、单遍、可追溯 —— 每一步都被记录", 24 / FPS)
        self.overview_mobs = VGroup(head, sub, cols)
        self.play(FadeOut(self.overview_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def lazy_rng(self):
        self.next_section("lazy_rng")
        head = t("最底层：实现 Iterator 的随机源", 34)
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
        self.wait(12 / FPS)

        # seed + budget notes on the right (clear of the words column below)
        seed_p = self.word_pill("seed", color=CYAN, h=0.6, fs=24)
        seed_p.to_corner(UP + RIGHT, buff=0.5).shift(DOWN * 0.8)
        seed_note = t('种子 = blake3("demo")', 21, DIM)
        seed_note.next_to(seed_p, DOWN, buff=0.2)
        if seed_note.get_right()[0] > config.frame_width / 2 - 0.3:
            seed_note.align_to(seed_p, RIGHT)
        budget = t("预算上限：4096 次取词", 21, DIM)
        budget.next_to(seed_note, DOWN, buff=0.45, aligned_edge=RIGHT)

        self.play(FadeIn(seed_p), FadeIn(seed_note), run_time=8 / FPS)
        self.play(FadeIn(budget), run_time=6 / FPS)

        # draws: labeled by meaning, hex abbreviated (the full values live in the trace)
        self.set_caption("迭代器不主动流动 —— 下游要一个，next() 才取一个", 20 / FPS)
        draw_labels = ["第1词 → 选主题", "第2词 → 选句式",
                       "第3词 → 填槽位0", "第4词 → 填槽位1"]
        words = VGroup()
        prev = budget
        for label in draw_labels:
            w = self.word_pill(label, color=WORD, h=0.52, fs=22)
            w.next_to(prev, DOWN, buff=0.32, aligned_edge=RIGHT)
            words.add(w)
            prev = w
        for w in words:
            self.play(FadeIn(w, shift=LEFT * 0.4), run_time=8 / FPS)
            self.wait(0.45)
        self.set_caption("整句话只消耗 4 次取词 —— 按需取值", 20 / FPS)

        self.lazy_mobs = VGroup(head, sub, src, seed_p, seed_note, budget, words)
        self.play(FadeOut(self.lazy_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def branch_prune(self):
        self.next_section("branch_prune")
        head = t("flat_map 展开，filter 修剪", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        rng_p = self.word_pill("SplitMix64", color=CYAN, h=0.5, fs=24)
        draws = t("第1词 / 第2词", 21, DIM, mono=True)
        theme_calc = t(f"第1词 % 4 → 主题「{D.THEMES[D.THEME]}」", 26, INK)
        cat = VGroup(*[self.word_pill(x, color=DIM, h=0.44, fs=22)
                       for x in ["中文目录", "英文目录"]]).arrange(DOWN, buff=0.4)
        themes = VGroup(*[self.word_pill(n, color=DIM, h=0.44, fs=22)
                          for n in D.THEMES]).arrange(DOWN, buff=0.34)
        frames = VGroup(*[self.word_pill(x, color=DIM, h=0.44, fs=21)
                          for x in ["step.begin", "step.credit"]]).arrange(DOWN, buff=0.4)

        rng_p.to_edge(LEFT, buff=0.7).shift(UP * 1.4)
        draws.next_to(rng_p, DOWN, buff=0.4)
        theme_calc.next_to(rng_p, RIGHT, buff=0.8).align_to(rng_p, UP)
        cat.next_to(theme_calc, RIGHT, buff=0.7).align_to(theme_calc, UP)
        themes.next_to(cat, RIGHT, buff=0.7).align_to(cat, UP)
        frames.next_to(themes, RIGHT, buff=0.7).align_to(themes, UP)
        chain = VGroup(rng_p, draws, theme_calc, cat, themes, frames)
        fit_width(chain, SAFE_W)
        chain.move_to(DOWN * 0.25)

        self.play(FadeIn(rng_p), FadeIn(draws), run_time=8 / FPS)

        self.show_banner((1, "map"), "第1词 → 主题")
        self.play(FadeIn(theme_calc, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(0.6)

        self.show_banner((3, "flat_map"), "一个值 → 双语目录")
        self.play(FadeIn(cat, lag_ratio=0.1), run_time=8 / FPS)
        self.wait(0.6)

        self.show_banner((4, "filter"), "只放行目标语言")
        keep_box = SurroundingRectangle(cat[1], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(keep_box), cat[0].animate.set_opacity(0.25), run_time=9 / FPS)
        self.set_caption("英文目录通过，中文目录被丢弃 —— 2 进 1 出", 18 / FPS)
        self.play(FadeOut(keep_box), FadeOut(cat[0]), run_time=8 / FPS)
        self.clear_caption()

        self.show_banner((5, "flat_map"), "目录 → 4 个主题行")
        self.play(FadeIn(themes, lag_ratio=0.08), run_time=10 / FPS)
        self.wait(0.5)
        self.show_banner((6, "filter"), "只留第1词选中的主题")
        kept_box = SurroundingRectangle(themes[2], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(kept_box),
                  *[themes[i].animate.set_opacity(0.25) for i in (0, 1, 3)],
                  run_time=10 / FPS)
        self.wait(0.8)

        self.show_banner((7, "flat_map"), "主题 → 2 个句式")
        self.play(FadeIn(frames, lag_ratio=0.08), run_time=8 / FPS)
        self.wait(0.5)
        self.show_banner((8, "filter"), "只留第2词选中的句式")
        fbox = SurroundingRectangle(frames[0], color=INSERT, buff=0.06, stroke_width=3)
        self.play(Create(fbox), frames[1].animate.set_opacity(0.25), run_time=9 / FPS)
        self.set_caption("2 + 4 + 2 行里，最后只剩 1 行：step.begin", 20 / FPS)

        self.branch_mobs = VGroup(head, rng_p, draws, theme_calc, cat[1],
                                  themes, frames, kept_box, fbox)
        self.play(FadeOut(self.branch_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def slot_grouping(self):
        self.next_section("slot_grouping")
        head = t("scan 聚组，flatten 只放行完整组", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)
        self.set_caption("候选行长什么样？—— 两槽 × 各 2 候选 + 1 个槽边界", 18 / FPS)

        rows = VGroup()
        for slot, owner, rank, words, kind in D.BANK_ROWS:
            if kind == "b":
                label = t("‖ 槽边界", 22, SUFFIX)
            else:
                text = " ".join(words)
                label = t(f"槽{slot[1]} 归属{owner} {text}", 22, DIM, mono=True)
            rows.add(label)
        rows.arrange(DOWN, buff=0.13, aligned_edge=LEFT)
        rows.to_edge(LEFT, buff=0.7).shift(DOWN * 0.35)

        self.show_banner((11, "flat_map"), "槽 → 候选行")
        self.play(FadeIn(rows, lag_ratio=0.05), run_time=24 / FPS)
        self.wait(10 / FPS)

        self.show_banner((12, "filter"), "候选必须属于当前槽")
        kept_idx = [0, 1, 4, 6, 7, 8]
        fade_idx = [2, 3, 5, 9]
        self.play(*[rows[i].animate.set_opacity(0.18) for i in fade_idx], run_time=10 / FPS)
        self.set_caption("10 行中 4 行归属不符 → 丢弃", 18 / FPS)
        self.clear_caption()

        self.show_banner((13, "scan"), "攒到槽边界才吐出一个完整组")
        g0 = SurroundingRectangle(VGroup(rows[0], rows[1], rows[4]),
                                  color=CYAN, buff=0.09, stroke_width=3, corner_radius=0.08)
        self.play(Create(g0), run_time=9 / FPS)
        group_chip0 = self.word_pill("组0 = [small, manageable]", color=CYAN, fs=22, h=0.5)
        chip_x = rows.get_right()[0] + 0.7
        fit_width(group_chip0, config.frame_width / 2 - 0.5 - chip_x)
        group_chip0.next_to(rows, RIGHT, buff=0.7).align_to(rows[0], UP)
        self.play(FadeIn(group_chip0, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(8 / FPS)
        g1 = SurroundingRectangle(VGroup(rows[6], rows[7], rows[8]),
                                  color=CYAN, buff=0.09, stroke_width=3, corner_radius=0.08)
        self.play(Create(g1), FadeOut(g0), run_time=9 / FPS)
        group_chip1 = self.word_pill("组1 = [at your own pace]", color=CYAN, fs=22, h=0.5)
        fit_width(group_chip1, config.frame_width / 2 - 0.5 - chip_x)
        group_chip1.next_to(group_chip0, DOWN, buff=0.5, aligned_edge=LEFT)
        self.play(FadeIn(group_chip1, shift=RIGHT * 0.3), run_time=8 / FPS)
        self.wait(8 / FPS)

        self.show_banner((14, "flatten"), "Some(组) → 组")
        chips = VGroup(group_chip0, group_chip1)
        self.play(*[chip.label.animate.set_color(INK) for chip in chips], run_time=6 / FPS)
        self.set_caption("scan 输出 Option —— flatten 拿掉这层包装", 18 / FPS)

        self.slot_mobs = VGroup(head, rows, chips, g1)
        self.play(FadeOut(self.slot_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def zip_choice(self):
        self.next_section("zip_choice")
        head = t("zip 配对，map 在组内采样", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        group0 = self.word_pill("[small, manageable]", color=CYAN, fs=24)
        group1 = self.word_pill("[at your own pace, …]", color=CYAN, fs=24)
        groups = VGroup(group0, group1).arrange(DOWN, buff=0.7)
        groups.to_edge(LEFT, buff=0.8).shift(DOWN * 0.4)

        w2 = self.word_pill("第3词", color=WORD, fs=24, h=0.5)
        w3 = self.word_pill("第4词", color=WORD, fs=24, h=0.5)
        w2.next_to(group0, RIGHT, buff=1.6)
        w3.next_to(group1, RIGHT, buff=1.6)
        words = VGroup(w2, w3)

        self.show_banner((15, "zip"), "完整组 × 随机词")
        self.play(FadeIn(groups), run_time=8 / FPS)
        self.play(FadeIn(words), run_time=8 / FPS)
        pair_arrows = VGroup(
            arrow_between(group0, w2), arrow_between(group1, w3))
        self.play(Create(pair_arrows), run_time=8 / FPS)
        self.set_caption("zip 把每组和下一个随机词锁在一起", 18 / FPS)

        self.show_banner((16, "map"), "词 % 组长 → 选中候选")
        pair0 = t("选中 manageable", 26, CHOICE, mono=False)
        pair0.next_to(w2, RIGHT, buff=0.9)
        pair1 = t("选中 pace 词组", 26, CHOICE, mono=False)
        pair1.next_to(w3, RIGHT, buff=0.9)
        self.play(FadeIn(pair0), run_time=8 / FPS)
        self.wait(6 / FPS)
        self.play(FadeIn(pair1), run_time=8 / FPS)
        self.set_caption("先做拒绝采样，再取模 —— 避免取模偏置", 18 / FPS)

        self.zip_mobs = VGroup(head, groups, words, pair_arrows, pair0, pair1)
        self.play(FadeOut(self.zip_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def chain_suffix(self):
        self.next_section("chain_suffix")
        head = t("flat_map 造片段，chain 补句尾", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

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
        self.set_caption("蓝色 = 固定槽前缀，琥珀 = 随机选中的词", 18 / FPS)

        suffix = VGroup(*[self.word_pill(w, color=SUFFIX, h=0.5, fs=23)
                          for w in [".", "句末"]]).arrange(RIGHT, buff=0.16)
        suffix.next_to(frags, DOWN, buff=0.9).align_to(frags, LEFT)
        plus = t("+", 40, DIM).next_to(suffix, LEFT, buff=0.3)

        self.show_banner((18, "chain"), "把句尾接到主流上")
        self.play(FadeIn(plus), FadeIn(suffix, shift=UP * 0.4), run_time=9 / FPS)
        self.wait(10 / FPS)
        joined_label = t("chain 之后：5 个片段依次流动", 24, DIM)
        joined_label.next_to(suffix, DOWN, buff=0.8)
        self.play(FadeIn(joined_label), run_time=7 / FPS)
        self.wait(14 / FPS)

        self.chain_mobs = VGroup(head, frags, suffix, plus, joined_label)
        self.play(FadeOut(self.chain_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def transitions(self):
        self.next_section("transitions")
        head = t("6 个可逆过渡操作", 36).to_edge(UP, buff=0.5)
        sub = t("配序号 → 去序号 → 包一层 → 拆一层 → 洗牌 → 复原", 22, DIM)
        sub.next_to(head, DOWN, buff=0.75)
        self.play(FadeIn(head), FadeIn(sub), run_time=9 / FPS)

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

        ordinal = t("序号 0", 26, MAGENTA, mono=False).next_to(frag, UP, buff=0.25)
        wrap = SurroundingRectangle(frag, color=MAGENTA, buff=0.12, stroke_width=2.5,
                                    corner_radius=0.1)
        self.set_caption("值没变 —— 包装换来换去：配序号、去序号、包一层、再拆一层", 18 / FPS)
        self.show_banner((19, "zip"), "× 序号")
        self.play(FadeIn(ordinal), run_time=6 / FPS)
        self.wait(10 / FPS)
        self.show_banner((20, "map"), "去序号")
        self.play(FadeOut(ordinal), run_time=6 / FPS)
        self.wait(4 / FPS)
        self.show_banner((21, "map"), "包成 Once")
        self.play(Create(wrap), run_time=7 / FPS)
        self.wait(10 / FPS)
        self.show_banner((22, "flatten"), "拆开 Once")
        self.play(FadeOut(wrap), run_time=7 / FPS)
        self.wait(8 / FPS)
        self.clear_caption()

        cards = VGroup()
        base_words = ["take", "one", "step", "at", "your", "own", "pace", ".", "句末"]
        for w in base_words:
            card = self.word_pill(w, color=FIXED, h=0.6, fs=24)
            cards.add(card)
        card_w = max(c.width for c in cards)
        card_h = max(c.height for c in cards)
        for c in cards:
            c[0].stretch_to_fit_width(card_w)
            c[0].stretch_to_fit_height(card_h)
        cards.arrange(RIGHT, buff=0.2)
        fit_width(cards, SAFE_W)
        cards.shift(DOWN * 0.9)
        original_centers = [c.get_center().copy() for c in cards]
        labels = VGroup(*[t(str(i), 17, DIM, mono=True) for i in range(len(base_words))])
        for c, lab in zip(cards, labels):
            lab.next_to(c, DOWN, buff=0.12)

        self.show_banner((23, "map"), "固定种子 2 洗牌")
        self.play(FadeOut(frag), FadeOut(ops_row), run_time=8 / FPS)
        self.play(FadeIn(cards, lag_ratio=0.04), FadeIn(labels, lag_ratio=0.04),
                  run_time=12 / FPS)
        self.wait(0.8)
        self.play(*self.card_moves_to(
            [cards[4], cards[6]],
            [cards[6].get_center().copy(), cards[4].get_center().copy()],
        ), run_time=0.9)
        self.play(*self.card_moves_to(
            [cards[5], cards[7]],
            [cards[7].get_center().copy(), cards[5].get_center().copy()],
        ), run_time=0.9)
        self.set_caption("洗牌不碰主题与选词的随机源 —— 独立种子 2", 18 / FPS)
        self.wait(0.6)

        self.show_banner((24, "map"), "按原位复原")
        self.play(*self.card_moves_to(
            [cards[4], cards[6]], [original_centers[4], original_centers[6]],
        ), run_time=0.8)
        self.play(*self.card_moves_to(
            [cards[5], cards[7]], [original_centers[5], original_centers[7]],
        ), run_time=0.8)
        self.set_caption("带原位标签 → 排序即复原，完全可逆", 18 / FPS)

        self.trans_mobs = VGroup(head, sub, cards, labels)
        self.play(FadeOut(self.trans_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def revise_and_stop(self):
        self.next_section("revise_and_stop")
        head = t("编辑与刹车：插一个词，删一个词，到句末就停", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        # two-row grid so the stream fits the frame
        seq_words = ["take", "one", "manageable", "step", "at", "your",
                     "own", "pace", ".", "句末"]
        row_a = VGroup(*[self.word_pill(w, color=FIXED, h=0.56, fs=24)
                         for w in seq_words[:6]]).arrange(RIGHT, buff=0.18)
        row_b = VGroup(*[self.word_pill(w, color=FIXED, h=0.56, fs=24)
                         for w in seq_words[6:]]).arrange(RIGHT, buff=0.18)
        seq = VGroup(row_a, row_b).arrange(DOWN, buff=0.5, aligned_edge=LEFT)
        fit_width(seq, SAFE_W)
        seq.shift(UP * 0.5)

        self.show_banner((25, "flat_map"), "片段 → 单词流")
        self.play(FadeIn(seq, lag_ratio=0.05), run_time=12 / FPS)
        self.wait(8 / FPS)

        self.show_banner((26, "flat_map"), "规则 step.begin：take → try")
        take_pill = row_a[0]
        inserted = self.word_pill("try", color=INSERT, h=0.56, fs=24)
        inserted.next_to(take_pill, UP, buff=0.5)
        rule_note = t("插入 1 词", 21, INSERT)
        rule_note.next_to(inserted, RIGHT, buff=0.4)
        self.play(FadeIn(inserted, shift=DOWN * 0.3), FadeIn(rule_note), run_time=8 / FPS)
        self.play(inserted.animate.next_to(take_pill, LEFT, buff=0.18), run_time=8 / FPS)
        self.wait(10 / FPS)

        self.show_banner((27, "filter"), "删掉原锚点词 take")
        strike = SurroundingRectangle(take_pill, color=RED, buff=0.05, stroke_width=3)
        self.play(Create(strike), run_time=7 / FPS)
        self.set_caption("插 1 删 1 —— 编辑被计数，末尾断言恰好各 1 次", 18 / FPS)
        self.play(FadeOut(take_pill), FadeOut(strike), run_time=8 / FPS)
        self.wait(6 / FPS)
        self.clear_caption()

        self.show_banner((28, "take_while"), "遇到句末立即断流")
        end_pill = row_b[-1]
        stop_ring = SurroundingRectangle(end_pill, color=RED, buff=0.08, stroke_width=4)
        self.play(Create(stop_ring), run_time=7 / FPS)
        after = t("句末之后没有值被伪造", 22, DIM)
        after.next_to(end_pill, DOWN, buff=0.6)
        self.play(FadeIn(after), run_time=7 / FPS)
        self.wait(14 / FPS)

        self.rev_mobs = VGroup(head, seq, inserted, rule_note, after, stop_ring)
        self.play(FadeOut(self.rev_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def text_fold(self):
        self.next_section("text_fold")
        head = t("文本化，然后 fold 拼句子", 34).to_edge(UP, buff=0.5)
        self.play(FadeIn(head), run_time=8 / FPS)

        # words as compact tags in a grid (not one long row)
        fold_words = ["try", "one", "manageable", "step", "at", "your",
                      "own", "pace", "."]
        row_a = VGroup(*[self.word_pill(w, color=FIXED, h=0.52, fs=22)
                         for w in fold_words[:5]]).arrange(RIGHT, buff=0.16)
        row_b = VGroup(*[self.word_pill(w, color=FIXED, h=0.52, fs=22)
                         for w in fold_words[5:]]).arrange(RIGHT, buff=0.16)
        seq = VGroup(row_a, row_b).arrange(DOWN, buff=0.4, aligned_edge=LEFT)
        fit_width(seq, SAFE_W)
        seq.shift(UP * 1.0)
        self.show_banner((30, "map"), "词元 → 文本")
        self.play(FadeIn(seq, lag_ratio=0.05), run_time=10 / FPS)
        self.wait(8 / FPS)

        self.show_banner((31, "scan"), "看过前文 → 决定空格")
        space = t("前面有词？→ 前置空格", 22, DIM)
        space.next_to(seq, DOWN, buff=0.5)
        self.play(FadeIn(space), run_time=8 / FPS)
        self.wait(0.6)
        self.show_banner((33, "scan"), "首词大写")
        cap_label = t("首词大写 try → Try", 24, CYAN, mono=False)
        cap_label.next_to(space, DOWN, buff=0.4)
        self.play(FadeIn(cap_label), run_time=8 / FPS)
        self.set_caption("scan 逐项携带状态：空格、大小写都由「之前」决定", 18 / FPS)

        # 34 fold: accumulate
        self.clear_caption()
        self.show_banner((34, "fold"), "String 拼接，512 字节上限")
        self.play(FadeOut(space), FadeOut(cap_label), run_time=6 / FPS)
        acc = t("", 34, INK, mono=True)
        acc.to_edge(DOWN, buff=1.1)
        chars = len(D.FINAL_TEXT)
        steps = [8, 14, 24, chars]
        for n in steps:
            self.play(FadeOut(acc), run_time=6 / FPS)
            acc = t(D.FINAL_TEXT[:n], 34, INK, mono=True).to_edge(DOWN, buff=1.1)
            self.play(FadeIn(acc), run_time=8 / FPS)
            self.wait(0.8)
        self.wait(0.5)
        final = t(D.FINAL_TEXT, 40, INK, mono=True)
        fit_width(final, SAFE_W)
        self.play(FadeOut(seq), Transform(acc, final.move_to(ORIGIN + UP * 0.4)),
                  run_time=10 / FPS)
        self.set_caption("4 次取词 · 34 个操作 · 一句鼓励", 26 / FPS)

        self.fold_mobs = VGroup(head, seq, acc)
        self.play(FadeOut(self.fold_mobs), run_time=8 / FPS)
        self.clear_chrome()

    def outro(self):
        self.next_section("outro")
        title = t("Try one manageable step at your own pace.", 40, INK, mono=True)
        fit_width(title, SAFE_W)
        seed_line = t(f'种子 = blake3("demo") = {D.SEED_U64}', 24, DIM, mono=True)
        seed_line.next_to(title, DOWN, buff=0.5)
        credit = t("LoveLaoJiCLI / encourage · 34-操作 Rust 迭代器管线", 24, DIM)
        credit.next_to(seed_line, DOWN, buff=0.6)
        underline = RoundedRectangle(corner_radius=0.02, width=title.width * 0.7,
                                     height=0.05, fill_color=CYAN, fill_opacity=1,
                                     stroke_width=0).next_to(title, UP, buff=0.25)
        self.play(FadeIn(title), Create(underline), FadeIn(seed_line), FadeIn(credit),
                  run_time=14 / FPS)
        self.wait(2.5)

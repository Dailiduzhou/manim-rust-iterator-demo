# encourage · Rust 迭代器管线可视化

用 [Manim CE](https://docs.manim.community/) 动画演示 [LoveLaoJiCLI/encourage](LoveLaoJiCLI/encourage)
的迭代器写法:一条 34 操作的 Rust 迭代器链如何把一个 `u64` 种子变成一句温柔鼓励。

**仓库不保存任何视频文件**;`media/` 已在 `.gitignore` 中,渲染产物只在本地。

## 视频讲了什么

依据 `encourage/src/pipeline.rs` 的真实执行 trace,分 9 段:

| 段落 | 展示的迭代器用法 |
|---|---|
| 惰性取词 | `impl Iterator for SplitMix64`、`Budgeted` 按需 draw(整句只 draw 4 次) |
| 展开与修剪 | `flat_map`(1→双语/4 主题/2 句式)、`filter`(10 进 6 出的槽归属过滤) |
| 聚组 | `scan`(攒到槽边界)+ `flatten`(只放行 `Some` 完整组) |
| 配对采样 | `zip`(组 × 新随机词)、`map`(组内采样,拒绝采样防取模偏置) |
| 片段与句尾 | `flat_map` 产片段、`chain` 接后缀 |
| 可逆过渡 | `zip→map→map(Once)→flatten→map 洗牌→map 复原`(6 个 TRANSITION 操作) |
| 编辑与刹车 | `flat_map` 插词 / `filter` 删原词 / `take_while` 遇 `End` 断流 |
| 文本化 | `map`、`scan`(空格、首词大写)、`fold` 拼句(512 字节上限) |
| 收尾 | 种子可复现:`encourage demo` |

动画中的每个数字(seed、draw 序号、`u64` 词值、过滤计数、洗牌置换、最终句子)
都来自真实程序输出,不是示意值。

## 渲染

```bash
# 低质量快速预览(30fps,480p)
env -u DISPLAY uv run python -m manim render -ql --frame_rate 30 \
    --disable_caching --media_dir media encourage_iterators.py IteratorPipeline

# 成片 1080p60 MP4
env -u DISPLAY uv run python -m manim render -qh --frame_rate 30 \
    --format mp4 --media_dir media encourage_iterators.py IteratorPipeline
```

产物位于 `media/videos/encourage_iterators/<质量>/IteratorPipeline.mp4`(注意排除
`partial_movie_files/`)。

## 数据来源(视频数字的可复现性)

```bash
cd LoveLaoJiCLI
./target/debug/encourage demo        # -> Try one manageable step at your own pace.
cargo run -p encourage --example trace_dump   # 完整 34 阶段 trace
```

`encourage/examples/trace_dump.rs` 用与 CLI 相同的 `rng::seed(&["demo"])`
(blake3 keyed hash)导出全链路观测数据;`scene_data.py` 中的常量即取自它。

## 文件

- `encourage_iterators.py` — Manim 场景(唯一动画源码)
- `scene_data.py` — 从真实 trace 提取的常量
- `verify_frames.py` — 渲后帧检验(分辨率/越界/空白字形/内容下限)
- `LoveLaoJiCLI/` — git submodule,被演示的 Rust 仓库

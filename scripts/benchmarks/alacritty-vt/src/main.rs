//! Replays one input through alacritty_terminal and prints one JSON line with the time it took and a
//! checksum of the final state. Every iteration uses a fresh terminal. Creating it, its setup bytes, the
//! checksum and the snapshot are outside the timed part.

use std::{env, fs, hint::black_box, time::Instant};

use alacritty_terminal::{
    event::VoidListener,
    grid::{Dimensions, Grid},
    index::{Column, Line},
    term::{
        Config, Term, TermMode,
        cell::{Cell, Flags},
        test::TermSize,
    },
    vte::ansi::{self, Color, NamedColor},
};
use serde_json::{Value, json};

fn color(color: Color) -> Value {
    match color {
        Color::Spec(rgb) => json!([2, rgb.r, rgb.g, rgb.b]),
        Color::Indexed(index) => json!([1, index]),
        Color::Named(NamedColor::Foreground) => json!([0]),
        Color::Named(NamedColor::Background) => json!([0]),
        Color::Named(named) => json!([1, named as usize]),
    }
}

fn snapshot(term: &Term<VoidListener>) -> Value {
    let grid = term.grid();
    let mut rows = Vec::new();
    for y in 0..grid.screen_lines() {
        let row = &grid[Line(y as i32)];
        let mut cells = Vec::new();
        for x in 0..grid.columns() {
            let c = &row[Column(x)];
            let f = c.flags;
            let wide = if f.intersects(Flags::WIDE_CHAR_SPACER | Flags::LEADING_WIDE_CHAR_SPACER) {
                0
            } else if f.contains(Flags::WIDE_CHAR) {
                2
            } else {
                1
            };
            let mut text = vec![c.c as u32];
            text.extend(c.zerowidth().unwrap_or_default().iter().map(|&c| c as u32));
            let underline = if f.contains(Flags::UNDERLINE) {
                1
            } else if f.contains(Flags::DOUBLE_UNDERLINE) {
                2
            } else if f.contains(Flags::UNDERCURL) {
                3
            } else if f.contains(Flags::DOTTED_UNDERLINE) {
                4
            } else if f.contains(Flags::DASHED_UNDERLINE) {
                5
            } else {
                0
            };
            let flags = [
                Flags::BOLD,
                Flags::ITALIC,
                Flags::DIM,
                Flags::empty(),
                Flags::INVERSE,
                Flags::HIDDEN,
                Flags::STRIKEOUT,
                Flags::empty(),
            ]
            .iter()
            .enumerate()
            .fold(0u32, |bits, (i, flag)| {
                bits | (u32::from(!flag.is_empty() && f.contains(*flag)) << i)
            });
            cells.push(json!([
                text,
                wide,
                color(c.fg),
                color(c.bg),
                c.underline_color().map(color).unwrap_or(json!([0])),
                flags,
                underline,
                c.hyperlink().is_some()
            ]));
        }
        rows.push(json!([
            row[Column(grid.columns() - 1)]
                .flags
                .contains(Flags::WRAPLINE),
            cells
        ]));
    }
    // alacritty_terminal leaves theme defaults to its renderer. Use the
    // suite's declared common theme, then apply the terminal's OSC overrides.
    let mut colors: Value = serde_json::from_str(include_str!(
        "../../../../benchmarks/vt/default-colors.json"
    ))
    .unwrap();
    for i in 0..256 {
        if let Some(rgb) = term.colors()[i] {
            colors["palette"][i] = json!([rgb.r, rgb.g, rgb.b]);
        }
    }
    for (i, key) in [(256, "foreground"), (257, "background"), (258, "cursor")] {
        if let Some(rgb) = term.colors()[i] {
            colors[key] = json!([rgb.r, rgb.g, rgb.b]);
        }
    }
    json!({"schema":"termsplit.vt-portable-viewport.v1", "colors":colors, "columns":grid.columns(),
        "rows":grid.screen_lines(), "screen":u8::from(term.mode().contains(TermMode::ALT_SCREEN)),
        "history":grid.history_size(), "cursor":[grid.cursor.point.column.0, grid.cursor.point.line.0,
            term.mode().contains(TermMode::SHOW_CURSOR), grid.cursor.input_needs_wrap], "grid":rows})
}

// A checksum of this engine's own state, to find replays that end differently. It is not comparable
// with the digest of another engine.
fn checksum(term: &Term<VoidListener>) -> String {
    use std::hash::{DefaultHasher, Hash, Hasher};
    fn hash_color(value: Color, h: &mut DefaultHasher) {
        match value {
            Color::Named(n) => {
                0u8.hash(h);
                (n as usize).hash(h);
            }
            Color::Indexed(n) => {
                1u8.hash(h);
                n.hash(h);
            }
            Color::Spec(c) => {
                2u8.hash(h);
                [c.r, c.g, c.b].hash(h);
            }
        }
    }
    let grid = term.grid();
    let mut h = DefaultHasher::new();
    (
        grid.columns(),
        grid.screen_lines(),
        grid.history_size(),
        grid.cursor.point.column.0,
        grid.cursor.point.line.0,
        grid.cursor.input_needs_wrap,
        term.mode().bits(),
    )
        .hash(&mut h);
    for y in 0..grid.screen_lines() {
        for x in 0..grid.columns() {
            let c = &grid[Line(y as i32)][Column(x)];
            c.c.hash(&mut h);
            c.flags.bits().hash(&mut h);
            c.zerowidth().hash(&mut h);
            hash_color(c.fg, &mut h);
            hash_color(c.bg, &mut h);
            c.underline_color().is_some().hash(&mut h);
            if let Some(color) = c.underline_color() {
                hash_color(color, &mut h);
            }
            c.hyperlink().is_some().hash(&mut h);
            if let Some(link) = c.hyperlink() {
                link.uri().hash(&mut h);
            }
        }
    }
    format!("{:016x}", h.finish())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args = env::args()
        .skip(1)
        .map(|arg| {
            let (key, value) = arg.split_once('=').ok_or("expected --name=value")?;
            Ok((key.to_owned(), value.to_owned()))
        })
        .collect::<Result<std::collections::BTreeMap<_, _>, Box<dyn std::error::Error>>>()?;
    let allowed = [
        "--corpus",
        "--iterations",
        "--columns",
        "--rows",
        "--chunk-bytes",
        "--history",
        "--prefill-file",
        "--snapshot-path",
        "--check-grid",
    ];
    for key in args.keys() {
        if !allowed.contains(&key.as_str()) {
            return Err(format!("unknown option: {key}").into());
        }
    }
    let integer = |key: &str, default: usize| -> Result<usize, Box<dyn std::error::Error>> {
        Ok(args
            .get(key)
            .map(|s| s.parse())
            .transpose()?
            .unwrap_or(default))
    };
    let columns = integer("--columns", 120)?;
    let rows = integer("--rows", 80)?;
    let iterations = integer("--iterations", 1)?;
    let chunk = integer("--chunk-bytes", 1024)?;
    if columns == 0 || rows == 0 || iterations == 0 || chunk == 0 {
        return Err("dimensions, iterations and chunks must be nonzero".into());
    }
    let history = match args
        .get("--history")
        .map(String::as_str)
        .unwrap_or("bounded-10000")
    {
        "zero" => 0,
        setting => match setting.strip_prefix("bounded-") {
            Some(lines) => lines.parse()?,
            None => return Err("unsupported history setting".into()),
        },
    };
    let input = fs::read(args.get("--corpus").ok_or("missing --corpus")?)?;
    let setup = args
        .get("--prefill-file")
        .map(fs::read)
        .transpose()?
        .unwrap_or_default();
    let make = || {
        let config = Config {
            scrolling_history: history,
            kitty_keyboard: true,
            ..Config::default()
        };
        let mut term = Term::new(config, &TermSize::new(columns, rows), VoidListener);
        let mut parser: ansi::Processor = ansi::Processor::new();
        parser.advance(&mut term, &setup);
        (term, parser)
    };
    let mut session = Some(make());
    let mut elapsed_ns = 0u128;
    for iteration in 0..iterations {
        if iteration != 0 {
            drop(session.take());
            session = Some(make());
        }
        let (term, parser) = session.as_mut().unwrap();
        let started = Instant::now();
        for bytes in input.chunks(chunk) {
            parser.advance(term, black_box(bytes));
        }
        // Alacritty buffers synchronized updates; include the deferred terminal
        // work in the measured region even when a recording ends inside one.
        parser.stop_sync(term);
        elapsed_ns += started.elapsed().as_nanos();
    }
    let (term, _) = session.as_ref().unwrap();
    if let Some(path) = args.get("--snapshot-path") {
        fs::write(path, serde_json::to_vec(&snapshot(term))?)?;
    }
    if let Some(path) = args.get("--check-grid") {
        let expected: Grid<Cell> = serde_json::from_slice(&fs::read(path)?)?;
        let mut actual = term.grid().clone();
        actual.initialize_all();
        actual.truncate();
        if expected != actual {
            return Err("Alacritty upstream golden grid mismatch".into());
        }
    }
    println!(
        "{}",
        json!({"schema":"termsplit.vt-adapter.v1","engine":"alacritty","columns":columns,"rows":rows,
        "chunk_bytes":chunk,"input_bytes":input.len(),
        "processed_bytes":input.len().checked_mul(iterations).ok_or("byte count overflow")?,
        "iterations":iterations,"elapsed_ns":elapsed_ns,"state_hash":checksum(term)})
    );
    Ok(())
}

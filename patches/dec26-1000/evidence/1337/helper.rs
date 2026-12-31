const RETAIN_SHAPED_LABEL_BYTES: usize = 4 * 1024;

pub struct PreparedLine {
    line: ShapedLine,
    run: TextRun,
    font_size: Pixels,
    generation: usize,
}

impl PreparedLine {
    #[inline(never)]
    fn take_current(
        slot: &mut Option<Box<Self>>,
        run: &TextRun,
        font_size: Pixels,
        generation: impl FnOnce() -> usize,
    ) -> Option<ShapedLine> {
        let prepared = slot.take()?;
        // The inherited paint style or font database can change after layout.
        // A second prepaint (e.g. autoscroll) uses the ordinary cache lookup.
        (prepared.font_size == font_size
            && prepared.run == *run
            && prepared.generation == generation())
        .then(|| prepared.line)
    }
}


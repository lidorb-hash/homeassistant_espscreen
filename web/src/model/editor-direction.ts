// The editor follows the locale, not the orientation of the physical screen.
export type EditorDirection = "ltr" | "rtl";
export type EditorPane = "sidebar" | "drawer";

export function editorDirection(locale: string): EditorDirection {
  return locale.toLowerCase().split("-")[0] === "he" ? "rtl" : "ltr";
}

function fromLeft(pane: EditorPane, dir: EditorDirection): boolean {
  return (pane === "sidebar") === (dir === "ltr");
}

export function paneWidth(pane: EditorPane, dir: EditorDirection,
  bounds: { left: number; right: number }, clientX: number): number {
  return fromLeft(pane, dir) ? clientX - bounds.left : bounds.right - clientX;
}

export function paneWidthDelta(pane: EditorPane, dir: EditorDirection,
  key: "ArrowLeft" | "ArrowRight", step: number): number {
  return (key === "ArrowRight" ? step : -step) * (fromLeft(pane, dir) ? 1 : -1);
}

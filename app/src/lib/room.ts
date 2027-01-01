/**
 * How tall the picture stands while it's made. The prompt under it shows in whole lines:
 * when it doesn't all fit above the buttons, the picture takes what would have been part of a line.
 */
export function pictureHeight(ideal: number, room: number, text: { top: number; height: number; line: number; rest: number }): number {
  const under = room - ideal;
  if (room <= 0 || text.height <= 0 || under <= 0 || text.top + text.height + text.rest <= under) return ideal;
  const lines = Math.min(Math.floor((under - text.top) / text.line), Math.round(text.height / text.line));
  return room - (lines > 0 ? text.top + lines * text.line : 0);
}

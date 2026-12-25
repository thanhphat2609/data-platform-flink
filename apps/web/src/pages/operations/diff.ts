// What is different between two texts, line by line.
export interface Line {
  text: string;
  change: "same" | "added" | "removed";
}

export function diff(before: string, after: string): Line[] {
  const [a, b] = [before ? before.split("\n") : [], after.split("\n")];
  // common[i][j]: how many lines the rest of a after i, and the rest of b after j, have in common
  const common = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i -= 1)
    for (let j = b.length - 1; j >= 0; j -= 1)
      common[i][j] = a[i] === b[j] ? common[i + 1][j + 1] + 1 : Math.max(common[i + 1][j], common[i][j + 1]);
  const lines: Line[] = [];
  let [i, j] = [0, 0];
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) {
      lines.push({ text: a[i], change: "same" });
      i += 1;
      j += 1;
    } else if (i < a.length && (j === b.length || common[i + 1][j] >= common[i][j + 1])) {
      lines.push({ text: a[i], change: "removed" });
      i += 1;
    } else {
      lines.push({ text: b[j], change: "added" });
      j += 1;
    }
  }
  return lines;
}

// The denominator is category mentions, including multi-select answers.
export function circularSegments(points) {
  const valid = points.filter((point) => Number.isFinite(point.count) && point.count > 0);
  const total = valid.reduce((sum, point) => sum + point.count, 0);
  let offset = 0;
  return valid.map((point) => {
    const share = point.count / total;
    const start = offset * Math.PI * 2 - Math.PI / 2;
    offset += share;
    const end = offset * Math.PI * 2 - Math.PI / 2;
    const coordinate = (angle) => `${100 + 92 * Math.cos(angle)} ${100 + 92 * Math.sin(angle)}`;
    const hash = Array.from(point.label).reduce((value, char) => (value * 31 + char.codePointAt(0)) >>> 0, 0);
    return {
      ...point,
      share,
      total,
      color: `hsl(${hash % 360} 48% 44%)`,
      fullCircle: valid.length === 1,
      path: `M 100 100 L ${coordinate(start)} A 92 92 0 ${share > 0.5 ? 1 : 0} 1 ${coordinate(end)} Z`,
    };
  });
}

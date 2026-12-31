'use strict';
function estimate(v) {
  const count = v.qty;
  const area = v.area || v.width * v.height * v.faces / 1e6;
  const surface = v.powder ? area * count : 0;
  const length = v.laser ? v.length * count : 0;
  const cut = v.laser ? length * v.meter + count * v.holes * v.pierce + v.setup : 0;
  const coat = v.powder ? surface * v.rate * v.layers + v.prep : 0;
  const material = count * v.stock;
  const base = cut + coat + material;
  const total = Math.max(v.minimum, base * (1 + v.markup / 100));
  const result = {length, surface, cut, coat, material, base, total, unit: total / count};
  if (!Object.values(result).every(Number.isFinite)) throw new RangeError('Invalid total');
  return result;
}
if (typeof module !== 'undefined') module.exports = estimate;

function calculate(item, quantity) {
  const prices = {cup: 850, plate: 1200};
  if (!Object.hasOwn(prices, item) || !Number.isInteger(quantity) || quantity < 1 || quantity > 500) {
    return null;
  }
  const discount = quantity >= 30 ? 10 : 0;
  const unit = prices[item] * (100 - discount) / 100;
  return {unit, discount, total: quantity * unit};
}

if (typeof module !== "undefined") module.exports = calculate;

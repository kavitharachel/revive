/*
 * ShopCart order pricing batch (legacy, ES5 style).
 *
 * Written for REVIVE in 2026 in the style of a 2010-era browser/Node pricing module. It is the
 * LEGACY ORACLE of the js-python migration pair and is executed for real under Node.js; it is not
 * modified by REVIVE. Its known behaviours (floating-point money, default lexicographic sort,
 * lenient parseInt/parseFloat) are listed in pairs/js_pricing/ledger.json.
 *
 * Input: one record per line, comma separated
 *   O,<order id>,<customer>,<coupon %>,<tax %>     starts an order
 *   L,<sku>,<quantity>,<unit price>                 a line of the current order
 *   anything else                                   ignored
 * Output: a pricing report, one string per line.
 */
var FREE_SHIP_MIN = 50;
var SHIP_FEE = 4.99;
var MAX_COUPON = 30;

function round2(x) {
  return Math.round(x * 100) / 100;
}

function priceOrders(lines) {
  var out = [];
  var order = null;
  var count = 0;
  var grand = 0;

  function flush() {
    if (!order) return;
    if (order.items.length === 0) {
      out.push('  NO ITEMS');
      order = null;
      return;
    }
    var coupon = order.coupon > MAX_COUPON ? MAX_COUPON : order.coupon;
    var disc = round2(order.subtotal * coupon / 100);
    var ship = order.subtotal >= FREE_SHIP_MIN ? 0 : SHIP_FEE;
    var taxable = order.subtotal - disc + ship;
    var tax = round2(taxable * order.tax / 100);
    var total = round2(taxable + tax);
    var totals = order.items.map(function (t) { return t.toFixed(2); });
    totals.sort();
    out.push('  SUBTOTAL ' + order.subtotal.toFixed(2));
    out.push('  DISCOUNT ' + disc.toFixed(2));
    out.push('  SHIPPING ' + ship.toFixed(2));
    out.push('  TAX ' + tax.toFixed(2));
    out.push('  TOTAL ' + total.toFixed(2));
    out.push('  TOP LINE ' + totals[totals.length - 1]);
    count = count + 1;
    grand = grand + total;
    order = null;
  }

  for (var i = 0; i < lines.length; i++) {
    var f = lines[i].split(',');
    if (f[0] === 'O') {
      flush();
      order = {id: f[1], customer: f[2], coupon: parseInt(f[3], 10), tax: parseFloat(f[4]),
               items: [], subtotal: 0};
      out.push('ORDER ' + f[1] + ' ' + f[2]);
    } else if (f[0] === 'L') {
      var qty = parseInt(f[2], 10);
      var price = parseFloat(f[3]);
      var line = round2(qty * price);
      order.items.push(line);
      order.subtotal = order.subtotal + line;
      out.push('  ' + f[1] + ' x' + qty + ' @ ' + price.toFixed(2) + ' = ' + line.toFixed(2));
    }
  }
  flush();
  out.push('SUMMARY ORDERS ' + count + ' GRAND ' + grand.toFixed(2));
  return out;
}

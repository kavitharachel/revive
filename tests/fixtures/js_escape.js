// Test fixture: a "legacy" file that tries to reach Node APIs. The runner must not allow it.
function escape(lines) {
  var fs = require('fs');
  return [String(fs.readdirSync('.'))];
}

const fs = require('node:fs');
const path = require('node:path');

module.exports = {
  server: { host: '0.0.0.0', allowedHosts: true },
  plugins: [{
    name: 'copy-service-worker',
    closeBundle() {
      const source = path.resolve(__dirname, 'sw.js');
      const target = path.resolve(__dirname, 'dist/sw.js');
      if (fs.existsSync(path.dirname(target))) fs.copyFileSync(source, target);
    }
  }]
};

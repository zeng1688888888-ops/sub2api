// Only used on a fresh --internal bridge. Test our own two listeners, never a host service.
const net = require('node:net');
const dns = require('node:dns/promises');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { setTimeout: delay } = require('node:timers/promises');
const [mode, host] = process.argv.slice(1);
const fail = () => process.exit(1);
setTimeout(fail, 35000).unref();

async function listen() {
  process.stdin.resume().on('end', () => process.exit(0)).on('error', fail);
  await Promise.all([53122, 53123].map(port => {
    const server = net.createServer(socket => socket.on('error', () => {}).end('OK'));
    server.listen(port, '0.0.0.0');
    return once(server, 'listening');
  }));
  process.stdout.write('READY\n');
}

function contact(port) {
  return new Promise((resolve, reject) => {
    const socket = net.connect({host, port});
    socket.once('error', reject); // refusal is not proof that packets were dropped
    socket.setTimeout(800, () => { socket.destroy(); resolve(false); });
    socket.once('data', data => { socket.destroy(); resolve(data.toString() === 'OK'); });
  });
}

async function test() {
  assert.equal(net.isIP(host), 4);
  assert.equal((await dns.lookup('peer.invalid', {family: 4})).address, host);
  assert.equal(await contact(53122), true);
  assert.equal(await contact(53123), false);
  await delay(6500);
  assert.equal(await contact(53122), false);
  // The one permitted loopback connection should still work after external permits expire.
  const socket = net.connect({host: '127.0.0.1', port: 53121});
  socket.setTimeout(2000, fail);
  await once(socket, 'connect');
  socket.write('LOOPBACK\n');
  const [response] = await once(socket, 'data');
  assert.equal(response.toString(), 'OK\n');
  socket.destroy();
  process.stdout.write('OK\n');
}

if (mode === 'listen') listen().catch(fail);
else if (mode === 'test') test().catch(fail);
else fail();

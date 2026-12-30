// Single-use loopback listener. Its only peer is the local Docker attach pipe.
// No destination, file, command or configuration is accepted over the wire.
const net = require('node:net');
const port = Number(process.argv[1]);
const done = () => process.exit(0);
setTimeout(done, 600_000);
process.stdin.on('end', done).on('error', done);
process.stdout.on('error', done);
process.stdin.resume();
let used = false;
const listener = net.createServer(socket => {
  if (used) return socket.destroy();
  used = true;
  listener.close();
  process.stdout.write('CONNECTED\n');
  socket.on('error', done).on('close', done);
  socket.pipe(process.stdout, { end: false });
  process.stdin.pipe(socket);
});
listener.listen({host: '127.0.0.1', port, backlog: 1}, () => process.stdout.write('READY\n'));

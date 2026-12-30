// Runs only in the networkless check, with made-up IDs and a disposable token on stdin.
const assert = require('node:assert/strict');
const os = require('node:os');
const fs = require('node:fs');
assert.deepEqual(Object.keys(os.networkInterfaces()), ['lo']);
assert.notEqual(process.getuid(), 0);
assert(!fs.existsSync('/var/run/docker.sock'));
assert(!fs.existsSync('/app/napcat'));
const {url, token, bot, group, sender, lab, privateText, groupText} = JSON.parse(fs.readFileSync(0));
assert.match(url, /^ws:\/\/127\.0\.0\.1:[0-9]+\/ws$/);
const ws = new WebSocket(url, {headers: {
  'X-Self-ID': String(bot), 'x-client-role': 'Universal',
  'User-Agent': 'OneBot/11', Authorization: 'Bearer ' + token,
}});
const fail = () => process.exit(1);
let mid = 0, sent = false, replies = 0;
setTimeout(fail, 20_000);
function command(text, user = sender, target = group) {
  ws.send(JSON.stringify({
    post_type: 'message', message_type: 'group', sub_type: 'normal', group_id: target,
    time: Math.floor(Date.now() / 1000), self_id: bot, sender: {user_id: user}, user_id: user,
    message_id: ++mid, message: [
      {type: 'at', data: {qq: String(bot)}}, {type: 'text', data: {text: ' ' + text}},
    ],
  }));
}
ws.onerror = fail;
ws.onopen = () => {
  const text = lab ? '绑定' : '联调';
  command(text, sender + 1);
  command(text, sender, group + 1);
  command(text, bot);
  command(lab ? '联调' : '绑定');
  setTimeout(() => { sent = true; command(text); }, 350);
};
ws.onmessage = ({data}) => {
  assert(sent);
  const {action, params, echo} = JSON.parse(data);
  let result = {message_id: 55};
  if (action === 'get_group_member_info') {
    assert(lab && params.user_id === bot && params.group_id === group);
    result = {user_id: bot, card: 'bot'};
  } else {
    assert.equal(params.message.length, 1);
    const [{type, data: {text}}] = params.message;
    assert.equal(type, 'text');
    if (++replies === 1) {
      assert.equal(action, 'send_private_msg');
      assert.equal(params.user_id, sender);
      if (lab) assert.match(text, /绑定码：[A-Z2-7]{12}/);
      else assert.equal(text, privateText);
    } else {
      assert.equal(replies, 2);
      assert.equal(action, 'send_group_msg');
      assert.equal(params.group_id, group);
      assert.equal(text, lab ? '已私聊发送，请查看 QQ 消息。' : groupText);
    }
  }
  ws.send(JSON.stringify({status: 'ok', retcode: 0, echo, data: result}));
  if (lab && replies === 2) ws.close();
};
ws.onclose = () => process.exit(replies === 2 ? 0 : 1);

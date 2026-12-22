export default {
  navigation: { label: '账号运营', create: '添加账号', import: '授权与导入', workspace: 'GPT 自动授权' },
  workspace: {
    description: '通过邮箱、密码和 2FA 登录导入 GPT 账号，并管理失效后的自动重登。',
    login: '批量登录', loginHint: '填写邮箱、密码与 2FA 长期密钥',
    import: '导入账号', importHint: '识别已有账号，保存加密登录资料',
    relogin: '失效重登', reloginHint: '导入后自动加入巡检与重登',
    settings: '导入设置', settingsHint: '可选：为本批账号设置名称前缀、代理和分组。',
    namePrefix: '名称前缀', namePlaceholder: '留空使用账号邮箱',
    optionsFailed: '无法加载代理和分组，请重试。',
    completed: '已有 {count} 个账号完成导入与自动重登登记。',
    busy: '本批任务仍在处理中。请等待完成，或先点击“停止本批处理”再离开。'
  },
  "twoFA": {
  "serviceRequired": "请先配置登录服务地址，再开始授权导入。",
  "serviceLoadFailed": "无法读取登录服务配置，请刷新后重试。",
  "checkService": "重新检查服务配置",
  "title": "2FA 登录导入",
  "label": "邮箱、密码与 2FA 首次登录",
  "hint": "每行一条：账号----密码----2FA 密钥（兼容逗号分隔），最多 100 条，同时处理 3 个账号。2FA 填写验证器的长期 TOTP 密钥，不是六位验证码。登录成功后自动导入账号、加密保存登录资料，并开启巡检和失效自动重登。首次登录与后续重登使用管理员配置的登录服务；账号密码与 2FA 密钥会发送到该服务。停止会取消后续处理，已提交操作仍可能完成。",
  "settings": "查看重登服务配置",
  "credentials": "登录凭据",
  "placeholder": "邮箱----密码----2FA 密钥",
  "nameHint": "账号名称可留空，默认使用邮箱；填写后作为名称前缀。点击“下一步”填写登录凭据。",
  "invalid": "请填写 1–100 条完整的邮箱、密码和 2FA，每行一条且邮箱不重复。",
  "start": "登录并导入",
  "retry": "继续未完成的记录",
  "stop": "停止本批处理",
  "ownedJobs": "仍有登录任务未确认结束，暂时不能关闭此窗口。可继续未完成的记录以恢复查询，或点击“停止本批处理”清理任务；清理失败后可再次尝试。",
  "reset": "导入另一批",
  "states": {
    "pending": "待处理",
    "login": "登录中…",
    "importing": "导入并登记凭证运营…",
    "created": "已导入并加入凭证运营",
    "skipped": "已有账号，已加入凭证运营",
    "failed": "登录未完成，可重试；请检查凭据与首次登录服务",
    "importFailed": "登录成功，但账号导入或自动重登登记未完成；修复服务后可继续重试，无需重新登录。"
  }
}
}

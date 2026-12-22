export default {
  navigation: { label: 'Account operations', create: 'Add account', import: 'Authorize & import', workspace: 'GPT auto authorization' },
  workspace: {
    description: 'Import GPT accounts using email, password and 2FA, and manage automatic reauthentication.',
    login: 'Batch login', loginHint: 'Enter email, password and the long-lived 2FA secret',
    import: 'Import accounts', importHint: 'Recognize existing accounts and encrypt login credentials',
    relogin: 'Automatic relogin', reloginHint: 'Enable monitoring and reauthentication after import',
    settings: 'Import settings', settingsHint: 'Optional: choose a name prefix, proxy and groups for this batch.',
    namePrefix: 'Name prefix', namePlaceholder: 'Leave empty to use the account email',
    optionsFailed: 'Could not load proxies and groups. Please retry.',
    completed: '{count} accounts have been imported and enrolled in automatic reauthentication.',
    busy: 'This batch still has active tasks. Wait for completion or stop the batch before leaving.'
  },
  "twoFA": {
  "serviceRequired": "Configure a login service endpoint before importing accounts.",
  "serviceLoadFailed": "Could not load login service configuration. Refresh and try again.",
  "checkService": "Check service configuration",
  "title": "2FA login and import",
  "label": "Initial login with email, password and 2FA",
  "hint": "Enter one account per line: email----password----2FA secret (commas are also accepted), up to 100 accounts and 3 concurrent logins. Use the long-lived TOTP secret, not a six-digit code. Successful accounts are imported with encrypted login credentials, monitoring and automatic reauthentication enabled. Initial login and reauthentication use the administrator-configured login service, which receives the email, password and 2FA secret. Stopping cancels further processing; submitted operations may still complete.",
  "settings": "View relogin service settings",
  "credentials": "Login credentials",
  "placeholder": "email----password----2FA secret",
  "nameHint": "Leave the name empty to use the email; otherwise it is used as a prefix. Click Next to enter login credentials.",
  "invalid": "Enter 1–100 complete email, password and 2FA entries, one per line with no duplicate emails.",
  "start": "Log in and import",
  "retry": "Continue unfinished entries",
  "stop": "Stop this batch",
  "ownedJobs": "Some login tasks are unresolved, so this window must stay open. Continue unfinished entries to resume them, or stop this batch to clean them up. If cleanup fails, you can try again.",
  "reset": "Import another batch",
  "states": {
    "pending": "Pending",
    "login": "Logging in…",
    "importing": "Importing and enrolling in Credential Operations…",
    "created": "Imported and enrolled in Credential Operations",
    "skipped": "Existing account enrolled in Credential Operations",
    "failed": "Login incomplete; retry or check credentials and the initial login service",
    "importFailed": "Login succeeded, but account import or automatic reauthentication enrollment is incomplete. After the service is fixed, retry without logging in again."
  }
}
}

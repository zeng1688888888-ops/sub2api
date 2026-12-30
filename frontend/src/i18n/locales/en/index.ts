import openaiRelogin from './openaiRelogin'
import tokenGuardV2 from './tokenGuardV2'
import adminAccessKeys from './adminAccessKeys'
import mcp from './mcp'
import landing from './landing'
import common from './common'
import dashboard from './dashboard'
import checkin from './checkin'
import stardrop from './stardrop'
import channelMonitorV2 from './channelMonitorV2'
import batchImage from './batchImage'
import admin from './admin'
import misc from './misc'

export default {
  openaiRelogin,
  tokenGuardV2,
  adminAccessKeys,
  mcp,
  ...landing,
  ...common,
  ...dashboard,
  checkin,
  stardrop,
  ...channelMonitorV2,
  ...batchImage,
  admin,
  ...misc,
}

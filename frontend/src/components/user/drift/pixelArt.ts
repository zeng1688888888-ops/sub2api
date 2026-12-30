import dash from '@/assets/velora/pixel/dash.png'
import keys from '@/assets/velora/pixel/keys.png'
import usage from '@/assets/velora/pixel/usage.png'
import monitor from '@/assets/velora/pixel/monitor.png'
import subs from '@/assets/velora/pixel/subs.png'
import gift from '@/assets/velora/pixel/gift.png'
import profile from '@/assets/velora/pixel/profile.png'
import orders from '@/assets/velora/pixel/orders.png'
import star from '@/assets/velora/pixel/star.png'
import money from '@/assets/velora/pixel/money.png'
import robot from '@/assets/velora/pixel/robot.png'
import gem from '@/assets/velora/pixel/gem.png'
import flash from '@/assets/velora/pixel/flash.png'
import pig from '@/assets/velora/pixel/pig.png'

import invite from '@/assets/velora/pixel/invite.png'
import bag from '@/assets/velora/pixel/bag.png'
import images from '@/assets/velora/pixel/images.png'
import mcp from '@/assets/velora/pixel/mcp.png'
import catalog from '@/assets/velora/pixel/catalog.png'

export const art = {
  dash,
  keys,
  usage,
  monitor,
  subs,
  gift,
  profile,
  orders,
  star,
  money,
  robot,
  gem,
  flash,
  pig,
  invite,
}
export const navArt: Record<string, string> = {
  '/dashboard': dash,
  '/keys': keys,
  '/usage': usage,
  '/monitor': monitor,
  '/subscriptions': subs,
  '/redeem': gift,
  '/profile': profile,
  '/orders': orders,
  '/purchase': bag,
  '/affiliate': invite,
  '/checkin': star,
  '/qq-binding': robot,
  '/available-channels': catalog,
  '/batch-image': images,
  '/settings/mcp': mcp,
}

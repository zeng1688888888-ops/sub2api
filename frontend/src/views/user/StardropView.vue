<template>
  <AppLayout>
    <div class="star-page" :aria-busy="busy">
      <section v-if="data" class="sky" :class="{ opening: award }">
        <div class="dust" aria-hidden="true"><i v-for="n in 58" :key="n" :style="spark(n)">✦</i></div>
        <div class="planet" aria-hidden="true" />
        <div class="planet small" aria-hidden="true" />
        <header>
          <span class="eyebrow">✦ &nbsp; STARDROP &nbsp; ✦</span>
          <h2>{{ t('stardrop.name') }}</h2>
          <p>{{ t(`stardrop.${notice}`, { step: money(data.current_threshold_cents), first: money(data.threshold_cents) }) }}</p>
        </header>
        <div class="stage">
          <div class="ring" /><div class="platform" /><div class="light" />
          <button type="button" class="box" :disabled="busy || !ready.length || !!award" :aria-label="t('stardrop.open')" @click="draw(false)">
            <img :src="base" class="base" alt="" draggable="false" />
            <img :src="lid" class="lid" alt="" draggable="false" />
          </button>
          <template v-if="award">
            <div class="confetti" aria-hidden="true"><i v-for="n in 36" :key="n" :style="{ '--angle': `${n * 137}deg`, '--length': `${80 + n * 29 % 140}px` }" /></div>
            <div class="result" role="status">
              <img :src="coin" alt="" /><strong>+{{ money(award.cents) }}</strong>
              {{ t('stardrop.credited') }} · × {{ award.count }}
            </div>
          </template>
        </div>
        <div class="actions">
          <span v-if="!award">{{ t('stardrop.canOpen', { n: ready.length }) }}</span>
          <button v-if="award" class="gold" :disabled="busy" @click="award = undefined">{{ t('stardrop.another') }}</button>
          <template v-else-if="ready.length">
            <button class="gold" :disabled="busy" data-test="open-one" @click="draw(false)">{{ t(busy ? 'stardrop.opening' : 'stardrop.open') }}</button>
            <button v-if="ready.length > 1" class="ghost" :disabled="busy" @click="draw(true)">{{ t(ready.length > batchSize ? 'stardrop.batch' : 'stardrop.all', { n: Math.min(batchSize, ready.length) }) }}</button>
          </template>
          <RouterLink v-else-if="data.enabled && !data.full && data.codes_enabled" class="gold" to="/redeem">{{ t('stardrop.redeem') }} →</RouterLink>
          <span v-else class="ghost">{{ t('stardrop.noBoxes') }}</span>
        </div>
      </section>
      <div v-if="error || !data" class="card flex flex-wrap items-center justify-center gap-4 p-6" role="status">
        {{ t(error || 'common.loading') }}
        <button v-if="!busy" class="btn btn-secondary" @click="load">{{ t('common.refresh') }}</button>
      </div>
      <template v-if="data && !revealing">
        <section class="card p-5">
          <div v-if="data.period_id" class="period">{{ t('stardrop.period', { n: data.period_id }) }}<template v-if="data.name"> · {{ data.name }}</template></div>
          <div class="line"><h3>{{ t('stardrop.progress') }}</h3><b>${{ data.progress }} / {{ money(data.threshold_cents) }}</b></div>
          <div class="track"><div :style="{ width: `${Math.min(100, Number(data.progress) * 10000 / data.threshold_cents)}%` }" /></div>
          <p v-if="data.enabled && !data.full" class="note">{{ t('stardrop.rule', { sources }) }}</p>
          <p v-if="data.pending" class="note" role="status">{{ t('stardrop.waiting') }}</p>
        </section>
        <section class="card p-5">
          <div class="line"><h3>{{ t('stardrop.mine') }}</h3><button class="btn btn-secondary btn-sm" :disabled="busy" @click="load">{{ t('common.refresh') }}</button></div>
          <p v-if="!opened.length" class="note">{{ t('stardrop.noHistory') }}</p>
          <ul v-else class="history">
            <li v-for="item in opened" :key="item.id" class="line">
              <img :src="coin" alt="" /><div class="grow">{{ t('stardrop.box', { id: item.id }) }}<small><template v-if="item.period_id">{{ t('stardrop.period', { n: item.period_id }) }} · </template>{{ formatDateTime(item.opened_at!) }}</small></div>
              <b>{{ item.cents ? '+' + money(item.cents) : '—' }}</b>
            </li>
          </ul>
        </section>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { wallet, openBoxes, type StarWallet, type Award } from '@/api/stardrop'
import { useAuthStore } from '@/stores/auth'
import { rewardAmount as money } from '@/utils/checkin'
import { formatDateTime } from '@/utils/format'
import AppLayout from '@/components/layout/AppLayout.vue'
import base from '@/assets/velora/stardrop/base.webp'
import lid from '@/assets/velora/stardrop/lid.webp'
import coin from '@/assets/velora/stardrop/star.webp'

const { t } = useI18n()
const auth = useAuthStore()
const data = ref<StarWallet>()
const busy = ref(false)
const revealing = ref(false)
const error = ref('')
const award = ref<Award>()
// Earned boxes never expire, so several periods can exceed the API's batch limit.
const batchSize = 100
const notice = computed(() => {
  if (data.value?.ended) return 'userEnded'
  if (data.value?.started === false) return 'userDraft'
  if (!data.value?.enabled) return 'paused'
  if (data.value.full) return 'full'
  return data.value.threshold_cents === data.value.current_threshold_cents ? 'intro' : 'firstStep'
})
const ready = computed(() => data.value?.boxes.filter(b => !b.opened_at) ?? [])
const opened = computed(() => data.value?.boxes.filter(b => b.opened_at) ?? [])
const sources = computed(() => [data.value?.codes_enabled && t('stardrop.codes'), data.value?.admin_enabled && t('stardrop.deposits')].filter(Boolean).join(' / '))
const spark = (n: number) => ({ left: `${(n * 43.4) % 100}%`, top: `${(n * n * 7.2) % 100}%`, fontSize: `${n % 5 === 0 ? 14 : n % 5 + 5}px`, animationDelay: `-${n / 4}s` })

async function load() {
  if (busy.value) return
  busy.value = true
  try {
    data.value = await wallet()
    if (error.value) void auth.refreshUser().catch(() => undefined)
    error.value = ''
  } catch { error.value = 'stardrop.error' } finally { busy.value = false }
}
async function draw(all: boolean) {
  if (busy.value || !ready.value.length || award.value) return
  const ids = ready.value.slice(0, all ? batchSize : 1).map(b => b.id)
  busy.value = true
  error.value = ''
  try {
    // No local draws. Start the animation only after the committed receipt.
    award.value = await openBoxes(ids)
    revealing.value = true
    if (!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      await new Promise(resolve => setTimeout(resolve, 1500))
    }
  } catch {
    error.value = 'stardrop.unknown'
  } finally {
    // A disconnected request may already have committed. Never replay with new IDs.
    void auth.refreshUser().catch(() => undefined)
    try { data.value = await wallet() } catch {
      if (!error.value) error.value = 'stardrop.error'
      if (data.value) data.value.boxes = data.value.boxes.filter(b => !ids.includes(b.id))
    }
    revealing.value = busy.value = false
  }
}
onMounted(load)
</script>

<style scoped>
.star-page{max-width:980px;margin:auto;display:grid;gap:18px;min-width:0}
.sky{position:relative;isolation:isolate;overflow:hidden;border-radius:25px;text-align:center;color:#fff;padding:32px 14px 29px;background:radial-gradient(ellipse at 49% 61%,#fda0ff 0,#9751ea 22%,#4e2bb5 49%,transparent 75%),linear-gradient(135deg,#151951,#281868 55%,#171548);box-shadow:inset 0 1px 1px #ffffff42,0 14px 35px -24px #5837c3}
header,.actions{position:relative;z-index:2}
.eyebrow{font-size:11px;letter-spacing:.26em;font-weight:800;color:#ffe8a6}
h2{font-size:clamp(28px,5vw,43px);font-weight:950;letter-spacing:.075em;color:#fff7d9;text-shadow:0 3px 0 #bb6a86,0 6px 18px #271045;margin:4px 0 8px}
header p{font-size:14px;line-height:1.65;color:#ede7ff;text-wrap:balance}
.dust,.dust i,.planet,.ring,.platform,.box,.box img,.light,.result,.confetti i{position:absolute;pointer-events:none}
.dust{inset:0}.dust i{color:#fff7d0;animation:shine 2.4s ease-in-out alternate infinite}
.planet{width:10%;aspect-ratio:1;border-radius:50%;left:10%;top:32%;transform:rotate(-26deg);background:radial-gradient(circle at 75% 25%,#ffb3f4,#945be8 43%,#4724a0 72%);opacity:.77}
.planet::before{content:'';position:absolute;inset:34% -39%;border:5px solid #ffc2ff;border-radius:50%;border-top-color:transparent;box-shadow:0 3px 0 #aa70ed}
.small{left:auto;right:11%;top:57%;width:6%;transform:rotate(27deg)}
.stage{position:relative;width:min(100%,660px);height:clamp(235px,59vw,324px);margin:8px auto 0;display:grid;place-items:center}
.ring{width:82%;height:34%;border-radius:50%;transform:rotate(-13deg);box-shadow:0 1px 2px #ffd4fc,0 -1px 2px #ffc8ef91,0 3px 9px #ec74ff}
.platform{width:65%;height:18%;bottom:6%;border-radius:50%;background:radial-gradient(ellipse,#7f35db 20%,#c985ff 61%,#ffe7fa 68%,#f4afff 69%);box-shadow:0 0 19px #ffbaff,0 7px 0 #6f3fdc,0 10px 0 #e6a7ff,0 18px 0 #5934ac,0 25px 13px #29157680}
.box{height:96%;aspect-ratio:1;top:-3%;pointer-events:auto;animation:float 3.6s ease-in-out infinite;filter:drop-shadow(0 15px 11px #51157477);border-radius:50%}
.box img{inset:0;width:100%;height:100%;object-fit:contain}
.actions{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:12px;font-size:14px;margin-top:11px}
.actions>span:first-child{width:100%;color:#fff2c3;font-weight:700}
.gold,.ghost{padding:12px 25px;font-weight:800;border-radius:99px;min-height:46px;line-height:22px}
.gold{font-size:17px;color:#69250a;background:linear-gradient(#fffbcb,#ffda67 55%,#ffb63f);box-shadow:inset 0 2px 2px white,0 4px 0 #cf6823,0 8px 24px #240b6255;min-width:170px}
.ghost{border:1px solid #ffffff60;background:#fcf9ff18;color:#fff}
.gold:hover,.ghost:hover{filter:brightness(1.08)}.actions button:disabled{opacity:.8;cursor:wait}
.line{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;font-size:14px}
h3{font-size:16px;font-weight:700}.note,.history small{display:block;font-size:13px;color:#83849a;margin-top:8px;line-height:1.65}
.period{font-weight:600;font-size:13px;color:#9671ea;margin-bottom:8px;overflow-wrap:anywhere}
.track{border-radius:10px;overflow:hidden;height:9px;background:#9e90bf33;margin:15px 0 8px}.track div{height:100%;border-radius:inherit;background:linear-gradient(90deg,#7754e8,#c577fa)}
.history{max-height:410px;overflow:auto}.history li{border-top:1px solid #9083a526;padding:12px 0}.history img{width:38px}.history b{color:#10ab82}.history small{margin-top:0}
.light{width:100%;aspect-ratio:1;opacity:0;mask-image:radial-gradient(#000,transparent 70%);background:repeating-conic-gradient(#fff8c594 0deg,transparent 5deg,transparent 15deg)}
.opening .box{animation:shake .62s ease-in-out forwards}.opening .lid{animation:lift .75s .59s ease-out forwards}.opening .base{animation:land .65s .62s ease-out forwards}
.opening .light{animation:burst 1.6s .48s ease-out forwards}.result{display:grid;place-items:center;top:6%;height:80%;font-size:15px;font-weight:700;animation:result .48s .94s ease-out both;text-shadow:0 3px 14px #592092}
.result img{height:clamp(95px,26vw,150px);animation:spin .86s .88s ease-out both;filter:drop-shadow(0 0 25px #fff490c4)}.result strong{color:#fff6ba;font-size:clamp(34px,7vw,54px);letter-spacing:-.035em}
.confetti i{left:50%;top:45%;width:8px;height:13px;background:#ffdf68;animation:launch 1.4s .62s ease-out both}.confetti i:nth-child(3n){background:#ff94ee}.confetti i:nth-child(2n){background:#90fffe;border-radius:50%}
@keyframes float{0%,100%{transform:translateY(-4px) rotate(-1.5deg)}50%{transform:translateY(5px) rotate(1deg)}}
@keyframes shine{from{opacity:.33}to{opacity:1;transform:translateY(-4px)}}
@keyframes shake{15%,50%,80%{transform:rotate(6deg)}30%,68%{transform:rotate(-6deg) scale(1.05)}90%{transform:translateY(8px) scale(1.1,.9)}}
@keyframes lift{to{opacity:0;transform:translate(83%,-42%) rotate(54deg) scale(.47)}}
@keyframes land{to{opacity:0;transform:translateY(16%) scale(.45,.26)}}
@keyframes burst{0%{opacity:0;transform:scale(.35)}35%{opacity:1;transform:scale(1.3) rotate(12deg)}100%{opacity:.68;transform:rotate(35deg)}}
@keyframes result{from{opacity:0;transform:scale(.45) translateY(20%)}to{opacity:1;transform:none}}
@keyframes spin{from{transform:rotateY(-250deg) scale(.14)}65%{transform:rotateY(35deg) scale(1.14)}to{transform:rotate(7deg)}}
@keyframes launch{0%{opacity:0;transform:scale(.3)}15%,65%{opacity:1}100%{opacity:0;transform:rotate(var(--angle)) translateX(var(--length)) rotate(350deg)}}
@media(max-width:540px){.sky{padding:22px 12px}.planet{left:6%;top:39%}.small{left:auto;right:4%;top:58%}.gold,.ghost{padding:10px 16px;min-width:auto;font-size:14px}.stage{height:238px}.box{max-width:100%}.actions{gap:9px}header p{font-size:12px}}
@media(prefers-reduced-motion:reduce){.sky *{animation-duration:.001s!important;animation-delay:0s!important;animation-iteration-count:1!important}}
</style>

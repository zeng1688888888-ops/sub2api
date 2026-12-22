<template>
  <button
    ref="trigger"
    type="button"
    class="bk-more"
    :aria-expanded="open"
    :aria-label="`${t('common.more')} · ${name}`"
    @click="open ? close() : show()"
    @keydown.down.prevent="show"
    @keydown.esc.prevent="close"
  >
    <span>{{ t('common.more') }}</span>
    <Icon name="chevronDown" size="xs" :stroke-width="2.2" aria-hidden="true" />
  </button>
  <Teleport to="body">
    <div
      v-if="open"
      ref="menu"
      class="bk-surface bk-pop bk-more-menu"
      role="group"
      :aria-label="name"
      :style="position"
      @keydown.esc.stop.prevent="close"
      @keydown.down.prevent="move(1)"
      @keydown.up.prevent="move(-1)"
      @focusout="onFocusOut"
    >
      <div class="bk-menu-heading" :title="name">{{ name }}</div>
      <button type="button" :class="active ? 'bk-stop' : 'bk-start'" @click="choose('toggle')">
        <Icon :name="active ? 'ban' : 'checkCircle'" size="sm" />{{ t(active ? 'keys.disable' : 'keys.enable') }}
      </button>
      <button type="button" @click="choose('edit')"><Icon name="edit" size="sm" />{{ t('keys.editKey') }}</button>
      <div class="bk-rule"></div>
      <button type="button" class="bk-delete" @click="choose('delete')"><Icon name="trash" size="sm" />{{ t('keys.deleteKey') }}</button>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { nextTick, ref, watch, type CSSProperties } from 'vue'
import { useI18n } from 'vue-i18n'
import Icon from '@/components/icons/Icon.vue'

defineProps<{ name: string; active: boolean }>()
const emit = defineEmits<{ action: [action: 'toggle' | 'edit' | 'delete'] }>()
const { t } = useI18n()
const trigger = ref<HTMLButtonElement>()
const menu = ref<HTMLElement>()
const open = ref(false)
const position = ref<CSSProperties>()

function place() {
  if (!trigger.value || !menu.value) return
  const rect = trigger.value.getBoundingClientRect()
  const { offsetHeight, offsetWidth } = menu.value
  const above = window.innerHeight - rect.bottom < offsetHeight + 14 && rect.top > window.innerHeight - rect.bottom
  position.value = {
    left: `${Math.max(8, Math.min(window.innerWidth - offsetWidth - 8, rect.right - offsetWidth))}px`,
    top: above ? undefined : `${rect.bottom + 7}px`,
    bottom: above ? `${window.innerHeight - rect.top + 7}px` : undefined,
    maxHeight: `${Math.max(0, (above ? rect.top : window.innerHeight - rect.bottom) - 15)}px`
  }
}
async function show() {
  open.value = true
  await nextTick()
  place()
  menu.value?.querySelector('button')?.focus({ preventScroll: true })
}
function close() {
  open.value = false
  trigger.value?.focus({ preventScroll: true })
}
function choose(action: 'toggle' | 'edit' | 'delete') {
  close()
  emit('action', action)
}
function move(step: number) {
  const items = Array.from(menu.value?.querySelectorAll('button') || [])
  const index = items.findIndex(item => item === document.activeElement)
  items[(index + step + items.length) % items.length]?.focus()
}
function onFocusOut(event: FocusEvent) {
  const next = event.relatedTarget
  if (next instanceof Node && next !== trigger.value && !menu.value?.contains(next)) open.value = false
}
function outside(event: Event) {
  const target = event.target
  if (target instanceof Node && !trigger.value?.contains(target) && !menu.value?.contains(target)) open.value = false
}
watch(open, (shown, _, cleanup) => {
  if (!shown) return
  document.addEventListener('pointerdown', outside, true)
  window.addEventListener('scroll', outside, true)
  window.addEventListener('resize', place)
  cleanup(() => {
    document.removeEventListener('pointerdown', outside, true)
    window.removeEventListener('scroll', outside, true)
    window.removeEventListener('resize', place)
  })
})
</script>

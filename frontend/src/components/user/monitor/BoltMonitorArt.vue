<template>
  <div class="vm-art" aria-hidden="true">
    <div class="vm-dots"></div>
    <svg class="vm-curves" viewBox="0 0 640 260" fill="none" preserveAspectRatio="none">
      <defs>
        <linearGradient id="vm-rings" x1="0" y1=".8" x2="1" y2=".3">
          <stop stop-color="#c7afff" stop-opacity="0" />
          <stop offset=".42" stop-color="#ab88ff" stop-opacity=".68" />
          <stop offset=".72" stop-color="#f2c9ff" />
          <stop offset="1" stop-color="#dcc7ff" stop-opacity=".1" />
        </linearGradient>
        <linearGradient id="vm-trace" x2="1" y2="0">
          <stop stop-color="#d6ff30" stop-opacity="0" />
          <stop offset=".17" stop-color="#d6ff30" />
          <stop offset=".43" stop-color="#eaff9a" />
          <stop offset=".57" stop-color="#d4ff56" stop-opacity=".21" />
          <stop offset=".79" stop-color="#eaff9a" />
          <stop offset="1" stop-color="#d6ff30" stop-opacity=".2" />
        </linearGradient>
        <pattern id="vm-cross" x="24" y="19" width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M4 0v8M0 4h8" stroke="#e7dcff" opacity=".46" />
        </pattern>
        <path
          id="vm-pulse"
          d="M0 135h75l10-14 10 24 15-77 16 118 17-67 12 24 8-8h50l8-14 7 26 11-9 8-3h234l14-30 13 53 14-37 10 14h40l10-16 14 35 10-19h46"
        />
      </defs>
      <rect width="640" height="260" fill="url(#vm-cross)" opacity=".63" />
      <g stroke="url(#vm-rings)" stroke-width="1.25" transform="rotate(-23 390 140)">
        <ellipse cx="405" cy="144" rx="263" ry="95" />
        <ellipse cx="405" cy="144" rx="278" ry="108" stroke-dasharray="3 5" />
        <ellipse cx="405" cy="144" rx="334" ry="120" opacity=".56" stroke-width=".8" />
      </g>
      <g stroke="url(#vm-rings)" opacity=".5" stroke-width=".9">
        <path
          v-for="i in 13"
          :key="i"
          :d="`M-8 ${158 + i * 9} C187 ${354 + i * 6} 437 ${-50 + i * 10} 665 ${49 + i * 7}`"
        />
      </g>
      <g stroke="url(#vm-trace)" stroke-linejoin="round" stroke-linecap="round">
        <use href="#vm-pulse" stroke-width="8" opacity=".26" style="filter: blur(6px)" />
        <use href="#vm-pulse" stroke-width="4" opacity=".25" style="filter: blur(1px)" />
        <use href="#vm-pulse" stroke-width="2.3" />
      </g>
      <circle cx="181" cy="135" r="9.5" fill="#d6ff36" opacity=".18" />
      <circle cx="181" cy="135" r="4" fill="#ebff91" />
    </svg>
    <svg class="vm-arc" viewBox="0 0 80 72" fill="none">
      <defs>
        <linearGradient id="vm-silver" x1="0" x2=".3" y2="1">
          <stop stop-color="#fdf4ff" />
          <stop offset=".35" stop-color="#eee7ff" />
          <stop offset=".68" stop-color="#bf95ff" />
          <stop offset="1" stop-color="#a369ff" />
        </linearGradient>
        <path id="vm-wavelet" d="M8 27q32-29 64 0M20 40q20-18 40 0M32 53q8-7.6 16 0" />
      </defs>
      <g stroke-linecap="round">
        <use href="#vm-wavelet" stroke="#683ba8" stroke-width="9" transform="translate(0 3)" />
        <use href="#vm-wavelet" stroke="url(#vm-silver)" stroke-width="8.5" />
        <use href="#vm-wavelet" stroke="#fff" stroke-width="1.7" transform="translate(0 -2)" opacity=".8" />
      </g>
    </svg>
    <div class="vm-bun">
      <img src="@/assets/velora/rabbit.webp" alt="" draggable="false" />
      <i class="vm-star vm-glint"></i>
    </div>
    <svg class="vm-thunder" viewBox="0 0 86 106">
      <defs>
        <linearGradient id="vm-slice" x1=".1" y1=".1" x2=".95" y2=".5">
          <stop stop-color="#fffeb0" />
          <stop offset=".32" stop-color="#c5fd20" />
          <stop offset=".5" stop-color="#cfff23" />
          <stop offset=".7" stop-color="#f3ff7d" />
          <stop offset=".94" stop-color="#ccfc21" />
          <stop offset="1" stop-color="#a6d212" />
        </linearGradient>
        <linearGradient id="vm-depth" x1="0" y1=".2" x2="0" y2="1">
          <stop stop-color="#c6ed0a" />
          <stop offset=".25" stop-color="#86a90e" />
          <stop offset=".5" stop-color="#edff69" />
          <stop offset=".55" stop-color="#a3ce0a" />
          <stop offset=".84" stop-color="#78930e" />
          <stop offset="1" stop-color="#b4da07" />
        </linearGradient>
        <path
          id="vm-zap"
          d="M39 6Q41 4 44 4h23q4 0 2 3L50 39l20-1q4 0 1 4L19 98q-4 3-2-2l15-39-23 1q-3 0-1-4Z"
        />
      </defs>
      <path
        d="M67 4q5 0 9 5 3 4 0 8L61 40q13-5 18 6 2 3-3 8L28 102q-4 5-12-4l10-32-9 1-9-9Z"
        fill="url(#vm-depth)"
      />
      <use href="#vm-zap" fill="url(#vm-slice)" stroke="#eeff80" stroke-width="1.7" />
      <path
        d="M14 52 41 8h21M54 42l12-1M23 89l12-31"
        fill="none"
        stroke="#fffed2"
        stroke-width="2.1"
        stroke-linecap="round"
      />
    </svg>
    <i class="vm-star vm-s1"></i>
    <i class="vm-star vm-s2"></i>
    <i class="vm-star vm-s3"></i>
    <i class="vm-star vm-s4"></i>
  </div>
</template>

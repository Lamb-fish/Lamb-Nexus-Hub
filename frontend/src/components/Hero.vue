<script setup lang="ts">
import { ArrowDown, ArrowUpRight } from 'lucide-vue-next'
import { ref, onMounted, onBeforeUnmount } from 'vue'
import small from '../assets/hero-banner-780.webp'
import banner from '../assets/hero-banner-1560.webp'
import large from '../assets/hero-banner-2172.webp'
const hero = ref<HTMLElement>()
const visible = ref(false)
let observer: IntersectionObserver | undefined
onMounted(() => {
  observer = new IntersectionObserver(([entry]) => {
    visible.value = entry.isIntersecting
  })
  if (hero.value) observer.observe(hero.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>
<template>
  <section class="brand-banner" aria-label="Lamb Nexus 社区">
    <div ref="hero" class="banner-image">
      <img
        :src="banner"
        :srcset="`${small} 780w, ${banner} 1560w, ${large} 2172w`"
        sizes="(max-width: 640px) calc(100vw - 28px), (max-width: 1080px) 94vw, min(91vw, 1392px)"
        width="2172"
        height="724"
        fetchpriority="high"
        alt="Lamb Nexus，小羊与书本、星图、密码学和量子计算公式"
      />
      <div class="hero-points" :class="{ paused: !visible }" aria-hidden="true">
        <i v-for="i in 7" :key="i" :style="{ '--i': i }" />
      </div>
    </div>
    <div class="banner-bar">
      <h1>Lamb Nexus Hub</h1>
      <p>连接技术探索者，分享代码、研究与独立写作。</p>
      <nav aria-label="社区快捷导航">
        <a href="#stream">
          探索社区
          <ArrowDown :size="14" />
        </a>
        <RouterLink to="/directory">
          博客导航
          <ArrowUpRight :size="15" />
        </RouterLink>
      </nav>
    </div>
  </section>
</template>
<style scoped>
.brand-banner {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 16px;
  margin: 18px 0 20px;
  box-shadow: 0 8px 28px #3f548d0b;
  background: var(--surface);
}
.banner-image {
  position: relative;
  background: #49609c;
}
.banner-image img {
  display: block;
  width: 100%;
  height: auto;
}
.banner-bar,
.banner-bar nav,
.banner-bar a {
  display: flex;
  align-items: center;
  gap: 14px;
}
.banner-bar {
  padding: 12px clamp(14px, 2vw, 30px);
  flex-wrap: wrap;
  row-gap: 7px;
}
.banner-bar h1 {
  font-size: clamp(16px, 1.5vw, 22px);
  letter-spacing: -0.045em;
}
.banner-bar p {
  font-size: 13px;
  color: var(--muted);
  animation: type-on 1s steps(24) both;
}
.banner-bar nav {
  margin-left: auto;
  gap: 18px;
}
.banner-bar a {
  gap: 5px;
  font-size: 13px;
  color: var(--accent);
}
@media (max-width: 640px) {
  .brand-banner {
    margin: 14px 0;
  }
  .banner-bar p {
    order: 3;
    flex-basis: 100%;
    font-size: 12px;
  }
  .banner-bar {
    gap: 6px;
  }
  .banner-bar nav {
    gap: 10px;
  }
  .banner-bar a {
    font-size: 11px;
  }
}
</style>

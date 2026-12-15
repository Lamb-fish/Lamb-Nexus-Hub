<template>
  <section class="error-page">
    <img src="./assets/mascot-404-480.webp" width="340" height="255" alt="404" />
    <h1>页面不存在</h1>
    <p class="muted">这个地址可能已变更，或文章已经移除。</p>
    <div class="actions">
      <RouterLink class="write-link" to="/">返回社区广场</RouterLink>
      <RouterLink class="text-btn" to="/explore">探索文章 →</RouterLink>
    </div>
  </section>
</template>

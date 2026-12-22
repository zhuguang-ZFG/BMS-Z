<script setup lang="ts">
import DefaultTheme from 'vitepress/theme'

const { Layout } = DefaultTheme
</script>

<template>
  <Layout>
    <template #doc-after>
      <div class="site-follow" aria-label="关注作者">
        <p class="site-follow-title">在别处接着学</p>
        <p class="site-follow-links">
          <a
            class="site-follow-link"
            href="https://space.bilibili.com/409227896"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span class="site-follow-kind">B 站</span>
            <span>小电讲电路</span>
            <span class="site-follow-arrow" aria-hidden="true">↗</span>
          </a>
          <span class="site-follow-link">
            <span class="site-follow-kind">公众号</span>
            <span>SiAi小宇宙<span class="site-follow-note">（微信搜一搜，回复「路线」）</span></span>
          </span>
        </p>
      </div>
    </template>
  </Layout>
</template>

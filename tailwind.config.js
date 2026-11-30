/** Tailwind 配置：只给 vendor/components 里抽出来的片段生成 CSS。
 * 用真 Tailwind CLI 而不是 CDN：投票时不该依赖网络，而且离线能保证"你投的就是这份"。 */
module.exports = {
  content: ['./vendor/components/**/*.html'],
  darkMode: 'class',
  theme: { extend: {} },
  plugins: [],
};

window.__ModuleLoader__.load({
  id: '@local/yinyu-recsys',
  factory(require) {
    const React = require('react');
    const h = React.createElement;

    const RECSYS_URL = 'http://127.0.0.1:8022';
    const TAB_KIND = 'yinyu-recsys';
    const TAB_ID = 'yinyu-recsys';
    const TITLE = '引语推荐系统';

    const token = (name) => `var(${name})`;

    // Guide-entry icon (inline SVG, no primitives import).
    function RecsysIcon(props) {
      return h('svg', {
        viewBox: '0 0 24 24', width: props.size || 16, height: props.size || 16,
        fill: 'none', stroke: 'currentColor', strokeWidth: 2,
        strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true,
      },
        h('path', { d: 'M5 6a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z' }),
        h('path', { d: 'M16 9h1a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-7a2 2 0 0 1-2-2v-1' }),
        h('path', { d: 'M8.5 8h4M8.5 11h4M8.5 14h2' }),
      );
    }

    // Tab body: the recsys web app, full height.
    function RecsysBody() {
      const [frameKey, setFrameKey] = React.useState(0);
      return h('div', {
        style: {
          display: 'flex', flex: '1 1 auto', flexDirection: 'column',
          height: '100%', minHeight: 0,
          color: token('--dsw-alias-label-primary'),
          background: token('--dsw-alias-bg-base'),
        },
      },
        h('div', {
          style: {
            display: 'flex', flex: '0 0 auto', alignItems: 'center', justifyContent: 'space-between',
            gap: 8, boxSizing: 'border-box', height: 38, padding: '5px 8px',
            borderBottom: '0.5px solid ' + token('--dsw-alias-border-l3'),
            color: token('--dsw-alias-label-secondary'),
            fontSize: 11,
          },
        },
          h('span', { style: { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, RECSYS_URL),
          h('button', {
            onClick: () => setFrameKey((k) => k + 1),
            style: {
              display: 'inline-flex', flex: '0 0 auto', alignItems: 'center', justifyContent: 'center',
              height: 24, padding: '0 8px', lineHeight: 1,
              color: token('--dsw-alias-label-secondary'),
              background: 'transparent', border: '0.5px solid ' + token('--dsw-alias-border-l2'),
              borderRadius: 'var(--dsw-radius-sm)', cursor: 'pointer', fontSize: 11,
            },
            title: '重新加载推荐服务', 'aria-label': '重新加载推荐服务',
          }, '重新加载'),
        ),
        h('div', {
          style: {
            position: 'relative', display: 'flex', flex: '1 1 auto',
            minWidth: 0, minHeight: 0,
          },
        },
          h('iframe', {
            key: frameKey, src: RECSYS_URL, title: TITLE,
            style: {
              flex: '1 1 auto', width: '100%', height: '100%',
              minWidth: 0, minHeight: 0, border: 0, background: '#ffffff',
            },
          }),
        ),
      );
    }

    // Floating quick-access button removed: it overlapped the right sidebar
    // (and the whale widget), and the 开始-panel guide card is the entry point.

    return {
      inject: ['slots', 'sidebarRight', 'sidebarRightTabs'],
      apply(ctx) {
        // Register the tab type + guide entry on the 开始 page.
        ctx.effect(() => ctx.sidebarRightTabs.register({
          id: TAB_ID,
          kind: TAB_KIND,
          priority: 'extension',
          title: () => TITLE,
          guide: [{
            id: 'yinyu-recsys', order: 35,
            title: () => TITLE,
            description: () => '打开引语提示词推荐系统（本地 8022 服务）',
            icon: RecsysIcon,
          }],
        }), 'yinyu-recsys.type');

        // Tab body.
        ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
          name: 'sidebar.right.pane.tab', key: TAB_ID,
        }, RecsysBody)), 'yinyu-recsys.body');

        // Coordinate with the whale widget (dsh-whale-widget): hide it while the
        // recsys tab is open so it does not occlude the sidebar. We publish the
        // open state on window (both the flag and a CustomEvent) because the
        // whale widget is a standalone injected script that may load before or
        // after this plugin; the event covers the after-order, the flag covers
        // the before-order (the widget reads it on init).
        try {
          const signal = () => {
            let open = false;
            try { open = ctx.sidebarRight.openTabs.getSnapshot().some((t) => t.kind === TAB_KIND); }
            catch (e) {}
            try { window.__dshYinyuRecsysOpen = open; } catch (e) {}
            try { window.dispatchEvent(new CustomEvent('yinyu-recsys-whale', { detail: { open } })); }
            catch (e) {}
          };
          try { ctx.sidebarRight.openTabs.subscribe(signal); } catch (e) {}
          signal();
        } catch (e) { console.warn('[yinyu-recsys] whale signal unavailable', e); }
      },
    };
  },
});

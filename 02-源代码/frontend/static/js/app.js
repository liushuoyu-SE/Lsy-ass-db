/* ============================================================
   学生学业与选课管理系统 - 前端单页应用（原生 JS，无第三方依赖）
   分层说明：本文件为展示层，仅通过 /api/* 接口与后端交互；
   所有业务规则（先修/容量/学分上限/成绩校验/权限）均由后端与数据库存储过程保证。
   ============================================================ */
(function () {
  'use strict';

  const appEl = document.getElementById('app');
  const modalRoot = document.getElementById('modal-root');
  const toastRoot = document.getElementById('toast-root');

  const state = {
    user: null,
    token: null,
    meta: null,
    view: '',
    selectedOfferingId: null,
    cache: {}
  };
  const filterState = {};

  /* ============================ 基础工具 ============================ */
  function esc(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function moneyLike(value, digits) {
    if (value === null || value === undefined || value === '') return '—';
    const num = Number(value);
    return Number.isNaN(num) ? esc(value) : num.toFixed(digits === undefined ? 1 : digits);
  }

  function formatError(err) {
    if (!err) return '操作失败';
    const code = err.code && /^E\d{3}$/.test(err.code) ? '[' + err.code + '] ' : '';
    return code + (err.message || '操作失败');
  }

  function toast(message, type) {
    const div = document.createElement('div');
    div.className = 'toast ' + (type || 'success');
    const icon = type === 'error' ? '✕' : type === 'warn' ? '!' : '✓';
    div.innerHTML = '<span class="toast-icon">' + icon + '</span><span>' + esc(message) + '</span>';
    toastRoot.appendChild(div);
    setTimeout(() => {
      div.style.opacity = '0';
      div.style.transition = 'opacity .25s';
      setTimeout(() => div.remove(), 260);
    }, 3600);
  }

  function $(selector, root) {
    return (root || document).querySelector(selector);
  }
  function $all(selector, root) {
    return Array.from((root || document).querySelectorAll(selector));
  }

  /* ============================ 模态框与表单 ============================ */
  function openModal(options) {
    const title = options.title || '';
    const width = options.width || 520;
    const contentHtml = options.contentHtml || '';
    const footerHtml = options.footerHtml || '';
    modalRoot.innerHTML = `
      <div class="modal-overlay" id="modal-overlay">
        <div class="modal" style="width:${width}px" role="dialog" aria-modal="true">
          <div class="modal-header">
            <h3>${esc(title)}</h3>
            <button class="modal-close" type="button" data-modal-close aria-label="关闭">×</button>
          </div>
          <div class="modal-body" id="modal-body">${contentHtml}</div>
          ${footerHtml ? `<div class="modal-footer" id="modal-footer">${footerHtml}</div>` : ''}
        </div>
      </div>`;
    const overlay = $('#modal-overlay');
    let closed = false;
    function close() {
      if (closed) return;
      closed = true;
      modalRoot.innerHTML = '';
      document.removeEventListener('keydown', onKey);
      if (typeof options.onClose === 'function') options.onClose();
    }
    function onKey(event) {
      if (event.key === 'Escape') close();
    }
    document.addEventListener('keydown', onKey);
    overlay.addEventListener('mousedown', (event) => {
      if (event.target === overlay) close();
    });
    $all('[data-modal-close]', modalRoot).forEach((btn) => btn.addEventListener('click', close));
    return {
      body: $('#modal-body', modalRoot),
      footer: $('#modal-footer', modalRoot),
      close
    };
  }

  function showConfirm(message, title) {
    return new Promise((resolve) => {
      let settled = false;
      const modal = openModal({
        title: title || '请确认操作',
        width: 440,
        contentHtml: `<p style="margin:4px 0 8px;color:var(--text-secondary);line-height:1.8">${esc(message)}</p>`,
        footerHtml: '<button class="btn" type="button" data-modal-close>取消</button>' +
                    '<button class="btn danger" type="button" id="confirm-ok">确定</button>',
        onClose: () => { if (!settled) { settled = true; resolve(false); } }
      });
      $('#confirm-ok', modal.footer).addEventListener('click', () => {
        settled = true;
        modal.close();
        resolve(true);
      });
    });
  }

  function fieldHtml(field, value) {
    const raw = (value === null || value === undefined) ? '' : value;
    const required = field.required ? 'required' : '';
    const full = field.full ? ' full' : '';
    let control = '';
    if (field.type === 'select') {
      const options = field.options || [];
      const optionHtml = (field.nullable ? `<option value="">（未设置）</option>` : '') +
        options.map((opt) => {
          const val = typeof opt === 'object' ? opt.value : opt;
          const label = typeof opt === 'object' ? opt.label : opt;
          const selected = String(val) === String(raw) ? ' selected' : '';
          return `<option value="${esc(val)}"${selected}>${esc(label)}</option>`;
        }).join('');
      control = `<select name="${esc(field.name)}" ${required}>${optionHtml}</select>`;
    } else if (field.type === 'textarea') {
      control = `<textarea name="${esc(field.name)}" rows="3" placeholder="${esc(field.placeholder || '')}" ${required}>${esc(raw)}</textarea>`;
    } else {
      const attrs = [
        `type="${field.type || 'text'}"`,
        `name="${esc(field.name)}"`,
        `value="${esc(raw)}"`,
        `placeholder="${esc(field.placeholder || '')}"`,
        required
      ];
      if (field.min !== undefined) attrs.push(`min="${field.min}"`);
      if (field.max !== undefined) attrs.push(`max="${field.max}"`);
      if (field.step !== undefined) attrs.push(`step="${field.step}"`);
      if (field.maxlength) attrs.push(`maxlength="${field.maxlength}"`);
      control = `<input ${attrs.filter(Boolean).join(' ')} />`;
    }
    return `<div class="form-field${full}">
      <label>${esc(field.label)}${field.required ? ' <span style="color:var(--danger)">*</span>' : ''}</label>
      ${control}
      ${field.hint ? `<div class="field-hint">${esc(field.hint)}</div>` : ''}
    </div>`;
  }

  function showForm(options) {
    const fields = options.fields || [];
    const values = options.values || {};
    const formHtml = `<form id="modal-form" novalidate>
      <div class="form-grid">${fields.map((f) => fieldHtml(f, values[f.name])).join('')}</div>
    </form>`;
    const modal = openModal({
      title: options.title,
      width: options.width || 560,
      contentHtml: formHtml,
      footerHtml: `<button class="btn" type="button" data-modal-close>取消</button>
                   <button class="btn primary" type="submit" form="modal-form" id="modal-submit">${esc(options.submitText || '保存')}</button>`
    });
    const form = $('#modal-form', modal.body);
    const submitBtn = $('#modal-submit', modal.footer);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!form.checkValidity()) {
        form.reportValidity();
        return;
      }
      const formData = new FormData(form);
      const result = {};
      fields.forEach((field) => {
        let value = formData.get(field.name);
        if (typeof value === 'string') value = value.trim();
        if (field.type === 'number') {
          result[field.name] = (value === '' || value === null) ? null : Number(value);
        } else if (field.type === 'date') {
          result[field.name] = value ? value : null;
        } else if (field.type === 'select' && field.nullable) {
          result[field.name] = value === '' ? null : value;
        } else {
          result[field.name] = value;
        }
      });
      submitBtn.disabled = true;
      const originalText = submitBtn.textContent;
      submitBtn.textContent = '保存中...';
      try {
        await options.onSubmit(result);
        modal.close();
      } catch (err) {
        toast(formatError(err), 'error');
        submitBtn.disabled = false;
        submitBtn.textContent = originalText;
      }
    });
    return modal;
  }

  /* ============================ 公共页面组件 ============================ */
  function pageHead(title, desc, actionsHtml) {
    return `<div class="page-head">
      <div><h2>${esc(title)}</h2><p class="desc">${esc(desc || '')}</p></div>
      ${actionsHtml ? `<div class="page-head-actions">${actionsHtml}</div>` : ''}
    </div>`;
  }

  function filterHtml(fields) {
    const items = fields.map((f) => {
      let control;
      if (f.type === 'select') {
        control = `<select name="${esc(f.name)}">${(f.options || []).map((opt) => {
          const val = typeof opt === 'object' ? opt.value : opt;
          const label = typeof opt === 'object' ? opt.label : opt;
          const selected = String(val) === String(f.value === undefined || f.value === null ? '' : f.value) ? ' selected' : '';
          return `<option value="${esc(val)}"${selected}>${esc(label)}</option>`;
        }).join('')}</select>`;
      } else {
        control = `<input type="${f.type || 'text'}" name="${esc(f.name)}" value="${esc(f.value === undefined || f.value === null ? '' : f.value)}" placeholder="${esc(f.placeholder || '')}" />`;
      }
      return `<div class="filter-item"><label>${esc(f.label)}</label>${control}</div>`;
    }).join('');
    return `<form class="filter-bar" id="filter-form">
      ${items}
      <div class="filter-actions">
        <button class="btn primary" type="submit">查询</button>
        <button class="btn ghost" type="button" id="filter-reset">重置</button>
      </div>
    </form>`;
  }

  function bindFilter(root, onQuery) {
    const form = $('#filter-form', root);
    if (!form) return;
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const values = {};
      for (const [key, value] of data.entries()) {
        values[key] = typeof value === 'string' ? value.trim() : value;
      }
      onQuery(values);
    });
    const reset = $('#filter-reset', form);
    if (reset) reset.addEventListener('click', () => onQuery({}));
  }

  function tableHtml(columns, rows) {
    const head = columns.map((col) => `<th${col.width ? ` style="width:${col.width}"` : ''}>${col.label}</th>`).join('');
    const body = rows.length
      ? rows.map((row) => `<tr>${columns.map((col) => {
          const content = col.render ? col.render(row) : esc(row[col.key] === null || row[col.key] === undefined ? '—' : row[col.key]);
          return `<td class="${col.cls || ''}">${content}</td>`;
        }).join('')}</tr>`).join('')
      : `<tr><td colspan="${columns.length}" class="table-empty">暂无满足条件的数据</td></tr>`;
    return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
  }

  function statusBadge(status) {
    const map = { '在读': 'green', '休学': 'orange', '退学': 'gray', '毕业': 'blue' };
    return `<span class="badge ${map[status] || 'gray'}">${esc(status || '—')}</span>`;
  }

  function gradeBadge(row) {
    if (row.grade_status === '缓考') return '<span class="badge gray">缓考（未出分）</span>';
    if (row.grade_status === '缺考') return `<span class="badge red">${moneyLike(row.grade, 1)} 缺考</span>`;
    if (row.grade === null || row.grade === undefined) return '<span class="badge gray">未出分</span>';
    const num = Number(row.grade);
    return `<span class="badge ${num >= 60 ? 'green' : 'red'}">${num.toFixed(1)}</span>`;
  }

  async function refreshMeta() {
    const res = await API.get('/api/meta');
    state.meta = res.data;
    return state.meta;
  }

  /* ============================ 登录页 ============================ */
  setTimeout(() => { /* placeholder to keep function ordering readable */ }, 0);

  function renderLogin() {
    document.title = '登录 · 学生学业与选课管理系统';
    const demoAccounts = [
      { account: 'admin', label: '管理员 admin' },
      { account: 'T0000002', label: '教师 T0000002' },
      { account: '20241104005', label: '学生 20241104005（孙磊）' },
      { account: '20241104003', label: '学生 20241104003（王五 · 预警样例）' }
    ];
    appEl.innerHTML = `
      <div class="login-page">
        <div class="login-card">
          <div class="login-hero">
            <div class="hero-brand">
              <div class="hero-logo">学</div>
              <div>
                <p class="hero-title">学生学业与选课管理系统</p>
                <div class="hero-sub">课题四 · 数据库原理课程设计</div>
              </div>
            </div>
            <div class="hero-main">
              <h2>让选课、成绩与学业预警<br/>在一个平台里闭环运转</h2>
              <p>面向教务管理员、教师、学生三类角色，覆盖基础信息维护、选课退选、成绩录入、成绩单与排名统计、学业预警等核心业务。</p>
            </div>
            <div class="hero-features">
              <span><b></b>选课校验：先修课程 / 25 学分上限 / 教学班容量</span>
              <span><b></b>成绩管理：自动生成个人成绩单、班级汇总与排名</span>
              <span><b></b>数据库保障：存储过程事务 + 触发器 + 视图</span>
            </div>
          </div>
          <div class="login-form-panel">
            <h3>欢迎登录</h3>
            <p class="login-hint">请输入账号与密码，系统将自动识别管理员 / 教师 / 学生身份</p>
            <form id="login-form">
              <div class="form-field">
                <label>账号</label>
                <input id="login-account" name="account" autocomplete="username" placeholder="管理员账号 / 教师工号 / 11 位学号" required />
              </div>
              <div class="form-field">
                <label>密码</label>
                <input id="login-password" name="password" type="password" autocomplete="current-password" placeholder="请输入登录密码" required />
              </div>
              <button class="btn primary login-btn" type="submit" id="login-submit">登 录</button>
            </form>
            <div class="demo-box">
              <div class="demo-box-title">演示账号（点击快速填入）</div>
              <div class="demo-chips">
                ${demoAccounts.map((d) => `<button type="button" class="demo-chip" data-account="${esc(d.account)}">${esc(d.label)}</button>`).join('')}
              </div>
              <div class="demo-password-note">统一演示密码：<code>Demo@1234</code>（部署时由 <code>scripts/init_demo_passwords.py</code> 写入口令哈希）</div>
            </div>
          </div>
        </div>
      </div>`;
    const form = $('#login-form');
    const submitBtn = $('#login-submit');
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const account = $('#login-account').value.trim();
      const password = $('#login-password').value;
      if (!account || !password) { toast('请输入账号和密码', 'warn'); return; }
      submitBtn.disabled = true;
      submitBtn.textContent = '登录中...';
      try {
        const res = await API.login(account, password);
        API.setSession(res.data.token, res.data.user);
        state.token = res.data.token;
        state.user = res.data.user;
        toast('欢迎，' + res.data.user.name, 'success');
        await enterApp();
      } catch (err) {
        toast(formatError(err), 'error');
        submitBtn.disabled = false;
        submitBtn.textContent = '登 录';
      }
    });
    $all('.demo-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        $('#login-account').value = btn.dataset.account;
        $('#login-password').value = 'Demo@1234';
        $('#login-password').focus();
      });
    });
  }

  function defaultViewForRole(role) {
    if (role === 'admin') return 'admin-dashboard';
    if (role === 'teacher') return 'teacher-offerings';
    return 'student-enroll';
  }

  const NAV_CONFIG = {
    admin: [
      { key: 'admin-dashboard', label: '数据概览', icon: '概' },
      { key: 'admin-classes', label: '班级管理', icon: '班' },
      { key: 'admin-students', label: '学生管理', icon: '生' },
      { key: 'admin-teachers', label: '教师管理', icon: '师' },
      { key: 'admin-courses', label: '课程管理', icon: '课' },
      { key: 'admin-offerings', label: '教学班管理', icon: '开' },
      { key: 'admin-summary', label: '班级成绩汇总', icon: '汇' },
      { key: 'admin-warnings', label: '学业预警', icon: '警' }
    ],
    teacher: [
      { key: 'teacher-offerings', label: '我的教学班', icon: '班' },
      { key: 'teacher-summary', label: '班级成绩汇总', icon: '汇' },
      { key: 'teacher-ranking', label: '课程排名', icon: '排' },
      { key: 'teacher-warnings', label: '学业预警', icon: '警' }
    ],
    student: [
      { key: 'student-enroll', label: '选课中心', icon: '选' },
      { key: 'student-mine', label: '我的选课', icon: '单' },
      { key: 'student-transcript', label: '我的成绩单', icon: '绩' },
      { key: 'student-ranking', label: '我的排名', icon: '排' },
      { key: 'student-warning', label: '学业预警', icon: '警' }
    ]
  };

  const PAGE_TITLES = {
    'admin-dashboard': '数据概览',
    'admin-classes': '班级管理',
    'admin-students': '学生管理',
    'admin-teachers': '教师管理',
    'admin-courses': '课程管理',
    'admin-offerings': '教学班管理',
    'admin-summary': '班级成绩汇总',
    'admin-warnings': '学业预警',
    'teacher-offerings': '我的教学班',
    'teacher-roster': '成绩录入',
    'teacher-summary': '班级成绩汇总',
    'teacher-ranking': '课程排名',
    'teacher-warnings': '学业预警',
    'student-enroll': '选课中心',
    'student-mine': '我的选课',
    'student-transcript': '我的成绩单',
    'student-ranking': '我的课程排名',
    'student-warning': '学业预警'
  };

  function renderShell() {
    const user = state.user;
    const nav = NAV_CONFIG[user.role];
    document.title = PAGE_TITLES[defaultViewForRole(user.role)] + ' · 学生学业与选课管理系统';
    appEl.innerHTML = `
      <div class="layout">
        <aside class="sidebar">
          <div class="brand">
            <div class="brand-logo">学</div>
            <div class="brand-text">
              <h1>学业与选课管理</h1>
              <p>课题四 · COURSE DESIGN</p>
            </div>
          </div>
          <nav class="nav" id="nav-menu">
            <div class="nav-section-label">功能菜单</div>
            ${nav.map((item) => `<button class="nav-item" data-view="${item.key}" type="button">
              <span class="nav-icon">${item.icon}</span><span>${esc(item.label)}</span>
            </button>`).join('')}
          </nav>
          <div class="sidebar-footer">
            当前学期：<strong>${esc(state.meta.current_term)}</strong><br/>
            登录账号：<strong>${esc(user.account)}</strong>
          </div>
        </aside>
        <div class="main-area">
          <header class="topbar">
            <div class="topbar-title" id="topbar-title">数据概览</div>
            <div class="user-box">
              <div class="avatar">${esc((user.name || '?').slice(0, 1))}</div>
              <div class="user-meta">
                <div class="user-name">${esc(user.name)}</div>
                <div class="user-role">${esc(user.role_label)} · ${esc(user.account)}</div>
              </div>
              <button class="btn sm" id="btn-logout" type="button">退出登录</button>
            </div>
          </header>
          <main class="content" id="content"></main>
        </div>
      </div>`;
    $all('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => navigate(btn.dataset.view));
    });
    $('#btn-logout').addEventListener('click', async () => {
      const ok = await showConfirm('确定要退出当前账号吗？', '退出登录');
      if (!ok) return;
      API.clearSession();
      state.user = null;
      state.token = null;
      state.meta = null;
      renderLogin();
    });
  }

  async function enterApp() {
    appEl.innerHTML = '<div class="boot-loading"><div class="spinner"></div><p>正在加载系统数据...</p></div>';
    try {
      await refreshMeta();
    } catch (err) {
      appEl.innerHTML = `<div class="boot-loading"><h3 style="color:var(--danger)">系统初始化失败</h3>
        <p>${esc(formatError(err))}</p><button class="btn primary" onclick="location.reload()">重新加载</button></div>`;
      return;
    }
    renderShell();
    await navigate(defaultViewForRole(state.user.role));
  }

  async function navigate(viewKey) {
    const role = state.user.role;
    const validKeys = NAV_CONFIG[role].map((item) => item.key);
    if (viewKey === 'teacher-roster' && role === 'teacher' && state.selectedOfferingId) {
      // 成绩录入页允许作为二级页面访问
    } else if (!validKeys.includes(viewKey)) {
      viewKey = defaultViewForRole(role);
    }
    state.view = viewKey;
    const activeKey = viewKey === 'teacher-roster' ? 'teacher-offerings' : viewKey;
    $all('.nav-item').forEach((btn) => btn.classList.toggle('active', btn.dataset.view === activeKey));
    const topTitle = $('#topbar-title');
    if (topTitle) topTitle.textContent = PAGE_TITLES[viewKey] || '';
    document.title = (PAGE_TITLES[viewKey] || '') + ' · 学生学业与选课管理系统';
    await renderCurrentView();
  }

  async function renderCurrentView() {
    const content = $('#content');
    if (!content) return;
    if (state.view === 'teacher-roster' && !state.selectedOfferingId) {
      state.view = 'teacher-offerings';
      return navigate('teacher-offerings');
    }
    content.innerHTML = '<div class="empty-block"><div class="spinner" style="margin:0 auto 12px"></div>加载中...</div>';
    const fn = VIEWS[state.view];
    if (!fn) {
      content.innerHTML = '<div class="card card-pad error-box"><h3>页面不存在</h3><p class="muted">请从左侧菜单重新选择功能。</p></div>';
      return;
    }
    try {
      await fn(content);
    } catch (err) {
      content.innerHTML = `<div class="card card-pad error-box">
        <h3>页面加载失败</h3>
        <p class="muted">${esc(formatError(err))}</p>
        <button class="btn primary" id="btn-retry">重新加载</button>
      </div>`;
      const retry = $('#btn-retry', content);
      if (retry) retry.addEventListener('click', () => renderCurrentView());
    }
  }

  /* ============================ 管理员：数据概览 ============================ */
  async function viewAdminDashboard(content) {
    const res = await API.get('/api/admin/overview');
    const c = res.data.counts;
    const term = res.data.current_term;
    const stat = (label, value, sub, cls, icon) => `
      <div class="stat-card ${cls}">
        <div class="stat-icon">${icon}</div>
        <div class="stat-label">${label}</div>
        <div class="stat-value">${value}</div>
        <div class="stat-sub">${sub}</div>
      </div>`;
    content.innerHTML = `
      <div class="hero-banner">
        <div>
          <h2>${esc(state.user.name)}，欢迎回来</h2>
          <p>这里是课题四「学生学业与选课管理系统」的运行概览，数据实时来自 MySQL 数据库。</p>
        </div>
        <div class="hero-term"><span>当前演示学期</span><strong>${esc(term)}</strong></div>
      </div>
      <div class="stat-grid">
        ${stat('在册学生', c.student_count, '覆盖 3 个行政班级', 'blue', '生')}
        ${stat('任课教师', c.teacher_count, '含教授 / 副教授 / 讲师', 'green', '师')}
        ${stat('课程总数', c.course_count, '必修课与选修课', 'blue', '课')}
        ${stat('教学班', c.offering_count, '2025秋 / 2026春 两个学期', 'orange', '开')}
        ${stat('选课记录', c.enrollment_count, '已选课程与成绩记录', 'green', '选')}
        ${stat('学业预警', c.warning_count, '不及格学分累计 ≥ 12 学分', c.warning_count ? 'red' : 'green', '警')}
      </div>
      <div class="card card-pad" style="margin-bottom:16px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <div><h3 style="margin:0;font-size:16px">常用操作</h3><div class="muted small">基础数据维护、选课容量管理、成绩汇总与学业预警</div></div>
        </div>
        <div class="quick-grid">
          <button class="quick-card" data-goto="admin-students" type="button">
            <div class="q-icon">生</div><h4>学生管理</h4><p>维护学生信息、学籍状态，支持多条件查询</p>
          </button>
          <button class="quick-card" data-goto="admin-courses" type="button">
            <div class="q-icon">课</div><h4>课程管理</h4><p>维护课程学分与先修关系，支持环路校验</p>
          </button>
          <button class="quick-card" data-goto="admin-offerings" type="button">
            <div class="q-icon">开</div><h4>教学班管理</h4><p>按学期开设教学班并设置课程容量</p>
          </button>
          <button class="quick-card" data-goto="admin-warnings" type="button">
            <div class="q-icon">警</div><h4>学业预警</h4><p>查看预警名单并导出 CSV 报表</p>
          </button>
        </div>
      </div>
      <div class="info-strip blue">
        <span>ℹ</span>
        <div><strong>系统说明：</strong>选课与成绩录入均调用数据库存储过程（sp_enroll / sp_drop_course / sp_input_grade）在事务中完成；容量、成绩范围、学籍状态等约束由数据库触发器与 CHECK 约束共同兜底，应用层直接解析错误码（如 E105 先修未通过、E107 容量已满）反馈给用户。</div>
      </div>`;
    $all('[data-goto]', content).forEach((btn) => btn.addEventListener('click', () => navigate(btn.dataset.goto)));
  }

  /* ============================ 管理员：班级管理 ============================ */
  async function viewAdminClasses(content) {
    const f = filterState.classes || {};
    const res = await API.get('/api/admin/classes', f);
    const rows = res.data;
    content.innerHTML = pageHead('班级管理', '维护班级基础信息，支持按班级名称、专业、年级多条件查询', '<button class="btn primary" id="btn-add">+ 新增班级</button>') +
      filterHtml([
        { name: 'keyword', label: '关键字', value: f.keyword, placeholder: '班级名称 / 专业 / 班主任' },
        { name: 'major', label: '专业', value: f.major, placeholder: '如 软件工程' },
        { name: 'grade', label: '入学年级', type: 'number', value: f.grade, placeholder: '如 2024' }
      ]) +
      tableHtml([
        { label: '班级编号', key: 'class_id', width: '90px' },
        { label: '班级名称', render: (r) => `<span class="cell-main">${esc(r.class_name)}</span>` },
        { label: '专业', key: 'major' },
        { label: '年级', key: 'grade' },
        { label: '班主任', render: (r) => esc(r.advisor || '—') },
        { label: '学生人数', render: (r) => `<span class="badge blue">${r.student_count} 人</span>` },
        { label: '操作', width: '150px', cls: 'actions-cell', render: (r) => `
            <button class="btn sm" data-edit="${r.class_id}">编辑</button>
            <button class="btn sm danger-ghost" data-del="${r.class_id}">删除</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.classes = vals; renderCurrentView(); });

    function openClassForm(row) {
      showForm({
        title: row ? '编辑班级' : '新增班级',
        values: row || { grade: 2024 },
        fields: [
          { name: 'class_name', label: '班级名称', required: true, full: true, placeholder: '如 软件工程2403班' },
          { name: 'major', label: '所属专业', required: true, placeholder: '如 软件工程' },
          { name: 'grade', label: '入学年级', type: 'number', required: true, min: 2000, max: 2100, placeholder: '如 2024' },
          { name: 'advisor', label: '班主任', placeholder: '可选' }
        ],
        onSubmit: async (vals) => {
          const result = row ? await API.put('/api/admin/classes/' + row.class_id, vals) : await API.post('/api/admin/classes', vals);
          toast(result.message);
          await renderCurrentView();
        }
      });
    }
    $('#btn-add', content).addEventListener('click', () => openClassForm(null));
    $all('[data-edit]', content).forEach((btn) => btn.addEventListener('click', () => {
      const row = rows.find((r) => String(r.class_id) === btn.dataset.edit);
      openClassForm(row);
    }));
    $all('[data-del]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => String(r.class_id) === btn.dataset.del);
      const ok = await showConfirm(`确定删除班级「${row.class_name}」吗？若班级下仍有学生将无法删除。`, '删除班级');
      if (!ok) return;
      try {
        const result = await API.del('/api/admin/classes/' + row.class_id);
        toast(result.message);
        await renderCurrentView();
      } catch (err) {
        toast(formatError(err), 'error');
      }
    }));
  }

  /* ============================ 管理员：学生管理 ============================ */
  async function viewAdminStudents(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.students || {};
    const res = await API.get('/api/admin/students', f);
    const rows = res.data;
    const classOptions = meta.classes.map((c) => ({ value: c.class_id, label: c.class_name }));
    const classFilterOptions = [{ value: '', label: '全部班级' }].concat(classOptions);
    const statusOptions = [{ value: '', label: '全部状态' }].concat(meta.student_statuses.map((s) => ({ value: s, label: s })));
    content.innerHTML = pageHead('学生管理', '维护学生基础信息与学籍状态，支持按学号/姓名/班级/学籍状态多条件查询', '<button class="btn primary" id="btn-add">+ 新增学生</button>') +
      filterHtml([
        { name: 'keyword', label: '关键字', value: f.keyword, placeholder: '学号 / 姓名 / 电话' },
        { name: 'class_id', label: '所属班级', type: 'select', value: f.class_id, options: classFilterOptions },
        { name: 's_status', label: '学籍状态', type: 'select', value: f.s_status, options: statusOptions }
      ]) +
      tableHtml([
        { label: '学号', render: (r) => `<span class="mono">${esc(r.student_id)}</span>` },
        { label: '姓名', render: (r) => `<span class="cell-main">${esc(r.s_name)}</span>` },
        { label: '性别', key: 'gender' },
        { label: '出生日期', render: (r) => esc(r.birth_date || '—') },
        { label: '班级', key: 'class_name' },
        { label: '联系电话', render: (r) => esc(r.phone || '—') },
        { label: '学籍状态', render: (r) => statusBadge(r.s_status) },
        { label: '操作', width: '210px', cls: 'actions-cell', render: (r) => `
            <button class="btn sm" data-edit="${r.student_id}">编辑</button>
            <button class="btn sm" data-reset="${r.student_id}">重置密码</button>
            <button class="btn sm danger-ghost" data-del="${r.student_id}">删除</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.students = vals; renderCurrentView(); });

    function studentFields(isEdit) {
      const fields = [];
      if (!isEdit) {
        fields.push({ name: 'student_id', label: '学号', required: true, placeholder: '11 位数字，如 20241104006', hint: '格式：11 位数字；与数据库 CHECK 约束一致' });
      }
      fields.push(
        { name: 's_name', label: '姓名', required: true },
        { name: 'gender', label: '性别', type: 'select', required: true, options: ['男', '女'] },
        { name: 'birth_date', label: '出生日期', type: 'date' },
        { name: 'class_id', label: '所属班级', type: 'select', required: true, options: classOptions },
        { name: 'phone', label: '联系电话', placeholder: '可选' },
        { name: 's_status', label: '学籍状态', type: 'select', required: true, options: meta.student_statuses }
      );
      if (!isEdit) {
        fields.push({ name: 'password', label: '初始密码', placeholder: '不填则使用演示初始密码 Demo@1234', full: true });
      }
      return fields;
    }
    function openStudentForm(row) {
      showForm({
        title: row ? '编辑学生' : '新增学生',
        values: row || { gender: '男', s_status: '在读', class_id: classOptions[0] && classOptions[0].value },
        fields: studentFields(Boolean(row)),
        onSubmit: async (vals) => {
          const result = row ? await API.put('/api/admin/students/' + row.student_id, vals) : await API.post('/api/admin/students', vals);
          toast(result.message);
          await renderCurrentView();
        }
      });
    }
    $('#btn-add', content).addEventListener('click', () => openStudentForm(null));
    $all('[data-edit]', content).forEach((btn) => btn.addEventListener('click', () => {
      const row = rows.find((r) => r.student_id === btn.dataset.edit);
      openStudentForm(row);
    }));
    $all('[data-reset]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => r.student_id === btn.dataset.reset);
      const ok = await showConfirm(`确定将学生「${row.s_name}（${row.student_id}）」的密码重置为演示初始密码吗？`, '重置密码');
      if (!ok) return;
      try {
        const result = await API.post('/api/admin/students/' + row.student_id + '/reset-password');
        toast(result.message);
      } catch (err) { toast(formatError(err), 'error'); }
    }));
    $all('[data-del]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => r.student_id === btn.dataset.del);
      const ok = await showConfirm(`确定删除学生「${row.s_name}（${row.student_id}）」吗？已有选课记录的学生将被数据库外键保护，无法删除。`, '删除学生');
      if (!ok) return;
      try {
        const result = await API.del('/api/admin/students/' + row.student_id);
        toast(result.message);
        await renderCurrentView();
      } catch (err) { toast(formatError(err), 'error'); }
    }));
  }

  /* ============================ 管理员：教师管理 ============================ */
  async function viewAdminTeachers(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.teachers || {};
    const res = await API.get('/api/admin/teachers', f);
    const rows = res.data;
    const titleOptions = [{ value: '', label: '全部职称' }].concat(meta.teacher_titles.map((t) => ({ value: t, label: t })));
    content.innerHTML = pageHead('教师管理', '维护教师基础信息，支持按工号/姓名、职称、院系多条件查询', '<button class="btn primary" id="btn-add">+ 新增教师</button>') +
      filterHtml([
        { name: 'keyword', label: '关键字', value: f.keyword, placeholder: '教师工号 / 姓名' },
        { name: 'title', label: '职称', type: 'select', value: f.title, options: titleOptions },
        { name: 'dept', label: '所属院系', value: f.dept, placeholder: '如 计算机学院' }
      ]) +
      tableHtml([
        { label: '教师工号', render: (r) => `<span class="mono">${esc(r.teacher_id)}</span>` },
        { label: '姓名', render: (r) => `<span class="cell-main">${esc(r.t_name)}</span>` },
        { label: '职称', render: (r) => r.title ? `<span class="badge purple">${esc(r.title)}</span>` : '—' },
        { label: '所属院系', render: (r) => esc(r.dept || '—') },
        { label: '操作', width: '210px', cls: 'actions-cell', render: (r) => `
            <button class="btn sm" data-edit="${r.teacher_id}">编辑</button>
            <button class="btn sm" data-reset="${r.teacher_id}">重置密码</button>
            <button class="btn sm danger-ghost" data-del="${r.teacher_id}">删除</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.teachers = vals; renderCurrentView(); });

    function openTeacherForm(row) {
      const fields = [];
      if (!row) fields.push({ name: 'teacher_id', label: '教师工号', required: true, placeholder: 'T + 7 位数字，如 T0000005', hint: '格式：T 开头 + 7 位数字' });
      fields.push(
        { name: 't_name', label: '姓名', required: true },
        { name: 'title', label: '职称', type: 'select', nullable: true, options: meta.teacher_titles },
        { name: 'dept', label: '所属院系', placeholder: '可选，如 计算机学院' }
      );
      if (!row) fields.push({ name: 'password', label: '初始密码', placeholder: '不填则使用演示初始密码 Demo@1234', full: true });
      showForm({
        title: row ? '编辑教师' : '新增教师',
        values: row || { title: '讲师' },
        fields,
        onSubmit: async (vals) => {
          const result = row ? await API.put('/api/admin/teachers/' + row.teacher_id, vals) : await API.post('/api/admin/teachers', vals);
          toast(result.message);
          await renderCurrentView();
        }
      });
    }
    $('#btn-add', content).addEventListener('click', () => openTeacherForm(null));
    $all('[data-edit]', content).forEach((btn) => btn.addEventListener('click', () => {
      openTeacherForm(rows.find((r) => r.teacher_id === btn.dataset.edit));
    }));
    $all('[data-reset]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => r.teacher_id === btn.dataset.reset);
      const ok = await showConfirm(`确定将教师「${row.t_name}（${row.teacher_id}）」的密码重置为演示初始密码吗？`, '重置密码');
      if (!ok) return;
      try {
        const result = await API.post('/api/admin/teachers/' + row.teacher_id + '/reset-password');
        toast(result.message);
      } catch (err) { toast(formatError(err), 'error'); }
    }));
    $all('[data-del]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => r.teacher_id === btn.dataset.del);
      const ok = await showConfirm(`确定删除教师「${row.t_name}（${row.teacher_id}）」吗？已开课的教师会被数据库外键保护，无法删除。`, '删除教师');
      if (!ok) return;
      try {
        const result = await API.del('/api/admin/teachers/' + row.teacher_id);
        toast(result.message);
        await renderCurrentView();
      } catch (err) { toast(formatError(err), 'error'); }
    }));
  }

  /* ============================ 管理员：课程管理（含先修关系） ============================ */
  async function openPrereqModal(course) {
    let allCourses = state.cache.courses || [];
    const modal = openModal({
      title: `先修课程管理 · ${course.course_name}（${course.course_id}）`,
      width: 580,
      contentHtml: '<div id="prereq-body"><div class="empty-block">加载中...</div></div>',
      onClose: () => { renderCurrentView(); }
    });
    const body = $('#prereq-body', modal.body);

    async function load() {
      const res = await API.get('/api/admin/prerequisites', { course_id: course.course_id });
      const list = res.data;
      const existing = list.map((x) => x.prereq_course_id);
      const candidates = allCourses.filter((c) => c.course_id !== course.course_id && !existing.includes(c.course_id));
      body.innerHTML = `<p class="muted small" style="margin-top:0">先修规则：学生必须已通过下列先修课程（成绩 ≥ 60 分）才能选修本课程。新增关系时后端会检测先修环路（A 依赖 B 且 B 依赖 A），防止循环依赖。</p>` +
        (list.length ? `<div class="prereq-list">${list.map((x) => `
            <div class="prereq-row">
              <div><div class="name">${esc(x.prereq_course_name)}</div><div class="cell-sub mono">${esc(x.prereq_course_id)}</div></div>
              <button class="btn sm danger-ghost" type="button" data-remove="${esc(x.prereq_course_id)}">移除</button>
            </div>`).join('')}</div>` : '<div class="info-strip">该课程暂未设置先修课程。</div>') +
        `<div class="prereq-add">
          <div class="filter-item"><label>选择先修课程</label>
            <select id="prereq-select" ${candidates.length ? '' : 'disabled'}>
              ${candidates.length ? candidates.map((c) => `<option value="${esc(c.course_id)}">${esc(c.course_id)} · ${esc(c.course_name)}（${c.credit} 学分）</option>`).join('') : '<option value="">没有可添加的课程</option>'}
            </select>
          </div>
          <button class="btn primary" type="button" id="prereq-add-btn" ${candidates.length ? '' : 'disabled'}>添加先修关系</button>
        </div>`;
      $all('[data-remove]', body).forEach((btn) => btn.addEventListener('click', async () => {
        const ok = await showConfirm('确定移除该先修课程关系吗？', '移除先修课');
        if (!ok) return;
        try {
          const r = await API.del('/api/admin/prerequisites', { course_id: course.course_id, prereq_course_id: btn.dataset.remove });
          toast(r.message);
          await load();
        } catch (err) { toast(formatError(err), 'error'); }
      }));
      const addBtn = $('#prereq-add-btn', body);
      if (addBtn) addBtn.addEventListener('click', async () => {
        const select = $('#prereq-select', body);
        if (!select || !select.value) return;
        try {
          const r = await API.post('/api/admin/prerequisites', { course_id: course.course_id, prereq_course_id: select.value });
          toast(r.message);
          await load();
        } catch (err) { toast(formatError(err), 'error'); }
      });
    }
    await load();
  }

  async function viewAdminCourses(content) {
    const f = filterState.courses || {};
    const res = await API.get('/api/admin/courses', f);
    const rows = res.data;
    state.cache.courses = rows;
    const typeOptions = [{ value: '', label: '全部性质' }, { value: '必修', label: '必修' }, { value: '选修', label: '选修' }];
    content.innerHTML = pageHead('课程管理', '维护课程学分、学时、课程性质与先修关系，支持多条件查询', '<button class="btn primary" id="btn-add">+ 新增课程</button>') +
      filterHtml([
        { name: 'keyword', label: '关键字', value: f.keyword, placeholder: '课程编号 / 课程名称' },
        { name: 'course_type', label: '课程性质', type: 'select', value: f.course_type, options: typeOptions }
      ]) +
      tableHtml([
        { label: '课程编号', render: (r) => `<span class="mono">${esc(r.course_id)}</span>` },
        { label: '课程名称', render: (r) => `<span class="cell-main">${esc(r.course_name)}</span>` },
        { label: '学分', render: (r) => `${r.credit}` },
        { label: '课程性质', render: (r) => `<span class="badge ${r.course_type === '必修' ? 'blue' : 'orange'}">${esc(r.course_type)}</span>` },
        { label: '学时', render: (r) => `${r.hours} 学时` },
        { label: '先修课程', render: (r) => r.prerequisites ? `<span class="cell-sub">${esc(r.prerequisites)}</span>` : '<span class="muted">无</span>' },
        { label: '操作', width: '200px', cls: 'actions-cell', render: (r) => `
            <button class="btn sm" data-prereq="${r.course_id}">先修</button>
            <button class="btn sm" data-edit="${r.course_id}">编辑</button>
            <button class="btn sm danger-ghost" data-del="${r.course_id}">删除</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.courses = vals; renderCurrentView(); });

    function openCourseForm(row) {
      const fields = [];
      if (!row) fields.push({ name: 'course_id', label: '课程编号', required: true, placeholder: '2 位大写字母 + 4 位数字，如 CS3001', hint: '格式：2 位大写字母 + 4 位数字' });
      fields.push(
        { name: 'course_name', label: '课程名称', required: true, full: true },
        { name: 'credit', label: '学分', type: 'number', required: true, min: 1, max: 10, step: 1 },
        { name: 'course_type', label: '课程性质', type: 'select', required: true, options: ['必修', '选修'] },
        { name: 'hours', label: '总学时', type: 'number', required: true, min: 0, max: 200, step: 1 }
      );
      showForm({
        title: row ? '编辑课程' : '新增课程',
        values: row || { course_type: '选修', credit: 2, hours: 32 },
        fields,
        onSubmit: async (vals) => {
          const result = row ? await API.put('/api/admin/courses/' + row.course_id, vals) : await API.post('/api/admin/courses', vals);
          toast(result.message);
          await renderCurrentView();
        }
      });
    }
    $('#btn-add', content).addEventListener('click', () => openCourseForm(null));
    $all('[data-prereq]', content).forEach((btn) => btn.addEventListener('click', () => {
      const course = rows.find((r) => r.course_id === btn.dataset.prereq);
      openPrereqModal(course);
    }));
    $all('[data-edit]', content).forEach((btn) => btn.addEventListener('click', () => {
      openCourseForm(rows.find((r) => r.course_id === btn.dataset.edit));
    }));
    $all('[data-del]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => r.course_id === btn.dataset.del);
      const ok = await showConfirm(`确定删除课程「${row.course_name}（${row.course_id}）」吗？已有教学班或先修关系引用的课程无法删除。`, '删除课程');
      if (!ok) return;
      try {
        const result = await API.del('/api/admin/courses/' + row.course_id);
        toast(result.message);
        await renderCurrentView();
      } catch (err) { toast(formatError(err), 'error'); }
    }));
  }

  /* ============================ 管理员：教学班管理 ============================ */
  async function viewAdminOfferings(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.offerings || {};
    const [res, teachersRes] = await Promise.all([
      API.get('/api/admin/offerings', f),
      API.get('/api/admin/teachers')
    ]);
    const rows = res.data;
    const teachers = teachersRes.data;
    state.cache.teachers = teachers;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    const courseOptions = [{ value: '', label: '全部课程' }].concat(meta.courses.map((c) => ({ value: c.course_id, label: c.course_id + ' · ' + c.course_name })));
    const teacherOptions = [{ value: '', label: '全部教师' }].concat(teachers.map((t) => ({ value: t.teacher_id, label: t.teacher_id + ' · ' + t.t_name })));
    content.innerHTML = pageHead('教学班管理', '按学期、课程、教师开设教学班并设置容量；已选人数由数据库触发器自动维护', '<button class="btn primary" id="btn-add">+ 新增教学班</button>') +
      filterHtml([
        { name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions },
        { name: 'course_id', label: '课程', type: 'select', value: f.course_id, options: courseOptions },
        { name: 'teacher_id', label: '任课教师', type: 'select', value: f.teacher_id, options: teacherOptions }
      ]) +
      tableHtml([
        { label: '编号', render: (r) => `<span class="mono">#${r.offering_id}</span>`, width: '70px' },
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程', render: (r) => `<div class="cell-main">${esc(r.course_name)}</div><div class="cell-sub mono">${esc(r.course_id)} · ${r.credit} 学分</div>` },
        { label: '任课教师', render: (r) => `${esc(r.teacher_name)}<div class="cell-sub mono">${esc(r.teacher_id)}</div>` },
        { label: '容量', render: (r) => `${r.capacity}` },
        { label: '已选', render: (r) => `<span class="badge ${Number(r.enrolled_count) >= Number(r.capacity) ? 'red' : 'green'}">${r.enrolled_count} 人</span>` },
        { label: '剩余名额', render: (r) => `${r.remaining}` },
        { label: '上课安排', render: (r) => `${esc(r.classroom || '—')}<div class="cell-sub">${esc(r.schedule || '')}</div>` },
        { label: '操作', width: '150px', cls: 'actions-cell', render: (r) => `
            <button class="btn sm" data-edit="${r.offering_id}">编辑</button>
            <button class="btn sm danger-ghost" data-del="${r.offering_id}">删除</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.offerings = vals; renderCurrentView(); });

    const courseSelectOptions = meta.courses.map((c) => ({ value: c.course_id, label: c.course_id + ' · ' + c.course_name }));
    const teacherSelectOptions = teachers.map((t) => ({ value: t.teacher_id, label: t.teacher_id + ' · ' + t.t_name }));
    function openOfferingForm(row) {
      showForm({
        title: row ? '编辑教学班' : '新增教学班',
        width: 600,
        values: row || { term: meta.current_term, capacity: 60, classroom: '', schedule: '' },
        fields: [
          { name: 'course_id', label: '课程', type: 'select', required: true, options: courseSelectOptions },
          { name: 'teacher_id', label: '任课教师', type: 'select', required: true, options: teacherSelectOptions },
          { name: 'term', label: '开课学期', required: true, placeholder: '如 2026春 / 2025秋', hint: '格式：4 位年份 + 春/秋' },
          { name: 'capacity', label: '课程容量', type: 'number', required: true, min: 1, max: 500, step: 1, hint: '不能小于当前已选人数，否则触发器将拒绝（E402）' },
          { name: 'classroom', label: '上课地点', placeholder: '如 主楼302' },
          { name: 'schedule', label: '上课时间', placeholder: '如 周一3-4节' }
        ],
        onSubmit: async (vals) => {
          const result = row ? await API.put('/api/admin/offerings/' + row.offering_id, vals) : await API.post('/api/admin/offerings', vals);
          toast(result.message);
          await renderCurrentView();
        }
      });
    }
    $('#btn-add', content).addEventListener('click', () => openOfferingForm(null));
    $all('[data-edit]', content).forEach((btn) => btn.addEventListener('click', () => {
      openOfferingForm(rows.find((r) => String(r.offering_id) === btn.dataset.edit));
    }));
    $all('[data-del]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const row = rows.find((r) => String(r.offering_id) === btn.dataset.del);
      const ok = await showConfirm(`确定删除教学班「#${row.offering_id} ${row.term} ${row.course_name}」吗？已有选课记录的教学班无法删除。`, '删除教学班');
      if (!ok) return;
      try {
        const result = await API.del('/api/admin/offerings/' + row.offering_id);
        toast(result.message);
        await renderCurrentView();
      } catch (err) { toast(formatError(err), 'error'); }
    }));
  }

  /* ============================ 教师/管理员：班级成绩汇总 ============================ */
  async function viewStaffSummary(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.summary || {};
    const res = await API.get('/api/reports/class-summary', f);
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    const classOptions = [{ value: '', label: '全部班级' }].concat(meta.classes.map((c) => ({ value: c.class_id, label: c.class_name })));
    const courseOptions = [{ value: '', label: '全部课程' }].concat(meta.courses.map((c) => ({ value: c.course_id, label: c.course_id + ' · ' + c.course_name })));
    content.innerHTML = pageHead('班级成绩汇总', '基于视图 v_class_score_summary 按学期、班级、课程统计已出分成绩（平均分/最高分/最低分/及格率）',
        '<button class="btn" id="btn-export">导出 CSV</button>') +
      filterHtml([
        { name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions },
        { name: 'class_id', label: '班级', type: 'select', value: f.class_id, options: classOptions },
        { name: 'course_id', label: '课程', type: 'select', value: f.course_id, options: courseOptions }
      ]) +
      tableHtml([
        { label: '班级', render: (r) => `<div class="cell-main">${esc(r.class_name)}</div><div class="cell-sub">编号 ${r.class_id}</div>` },
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程', render: (r) => `<div class="cell-main">${esc(r.course_name)}</div><div class="cell-sub mono">${esc(r.course_id)}</div>` },
        { label: '已出分人数', render: (r) => `${r.graded_count} 人` },
        { label: '平均分', render: (r) => `<strong>${moneyLike(r.avg_score, 1)}</strong>` },
        { label: '最高分', render: (r) => moneyLike(r.max_score, 1) },
        { label: '最低分', render: (r) => moneyLike(r.min_score, 1) },
        { label: '及格率', render: (r) => {
            const rate = r.pass_rate === null || r.pass_rate === undefined ? null : Number(r.pass_rate);
            const cls = rate === null ? 'gray' : rate >= 80 ? 'green' : rate >= 60 ? 'orange' : 'red';
            return `<span class="badge ${cls}">${rate === null ? '—' : rate.toFixed(2) + '%'}</span>`;
          } }
      ], rows);
    bindFilter(content, (vals) => { filterState.summary = vals; renderCurrentView(); });
    $('#btn-export', content).addEventListener('click', async () => {
      try {
        const name = await API.download('/api/reports/class-summary/export' + API.buildQuery(f), '班级成绩汇总.csv');
        toast('已导出：' + name);
      } catch (err) { toast(formatError(err), 'error'); }
    });
  }

  /* ============================ 教师/管理员：课程排名 ============================ */
  async function viewStaffRanking(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.ranking || {};
    const res = await API.get('/api/reports/ranking', { term: f.term, course_id: f.course_id });
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    const courseOptions = [{ value: '', label: '全部课程' }].concat(meta.courses.map((c) => ({ value: c.course_id, label: c.course_id + ' · ' + c.course_name })));
    content.innerHTML = pageHead('课程排名', '基于视图 v_course_ranking 展示各教学班已出分学生的班内排名（同分并列，使用 RANK 窗口函数）') +
      filterHtml([
        { name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions },
        { name: 'course_id', label: '课程', type: 'select', value: f.course_id, options: courseOptions }
      ]) +
      tableHtml([
        { label: '教学班编号', render: (r) => `<span class="mono">#${r.offering_id}</span>` },
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程名称', render: (r) => `<span class="cell-main">${esc(r.course_name)}</span>` },
        { label: '班内排名', render: (r) => `<span class="badge ${r.rank_no === 1 ? 'orange' : 'blue'}">第 ${r.rank_no} 名</span>` },
        { label: '学号', render: (r) => `<span class="mono">${esc(r.student_id)}</span>` },
        { label: '姓名', key: 'student_name' },
        { label: '成绩', render: (r) => `<span class="badge ${Number(r.grade) >= 60 ? 'green' : 'red'}">${moneyLike(r.grade, 1)}</span>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.ranking = vals; renderCurrentView(); });
  }

  /* ============================ 教师/管理员：学业预警 ============================ */
  async function viewStaffWarnings(content) {
    const res = await API.get('/api/reports/warnings');
    const rows = res.data;
    content.innerHTML = pageHead('学业预警', '基于视图 v_academic_warning：不及格课程学分累计达到阈值（12 学分）的学生自动进入预警名单',
        '<button class="btn" id="btn-export">导出预警名单 CSV</button>') +
      `<div class="info-strip ${rows.length ? 'red' : 'green'}">
        <span>${rows.length ? '⚠' : '✓'}</span>
        <div>${rows.length ? `当前共有 <strong>${rows.length}</strong> 名学生触发学业预警，请及时安排学业辅导。<br/>` : '当前没有学生触发学业预警。<br/>'}
        预警口径：<strong>不及格学分累计 ≥ 12 学分</strong>（缺考按 0 分计为不及格；缓考成绩为 NULL，不计入不及格）。</div>
      </div>` +
      tableHtml([
        { label: '学号', render: (r) => `<span class="mono">${esc(r.student_id)}</span>` },
        { label: '姓名', render: (r) => `<span class="cell-main">${esc(r.student_name)}</span>` },
        { label: '班级', key: 'class_name' },
        { label: '不及格门数', render: (r) => `<span class="badge red">${r.failed_courses} 门</span>` },
        { label: '不及格学分', render: (r) => `<strong style="color:var(--danger)">${r.failed_credits} 学分</strong>` },
        { label: '加权平均绩点', render: (r) => moneyLike(r.weighted_gpa, 2) }
      ], rows);
    $('#btn-export', content).addEventListener('click', async () => {
      try {
        const name = await API.download('/api/reports/warnings/export', '学业预警名单.csv');
        toast('已导出：' + name);
      } catch (err) { toast(formatError(err), 'error'); }
    });
  }

  /* ============================ 教师：我的教学班与成绩录入 ============================ */
  async function viewTeacherOfferings(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.teacherOfferings || {};
    const res = await API.get('/api/teacher/offerings', { term: f.term });
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    content.innerHTML = pageHead('我的教学班', '查看本人任教的教学班，点击「查看名单 / 录入成绩」进入成绩管理') +
      filterHtml([{ name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions }]) +
      tableHtml([
        { label: '教学班编号', render: (r) => `<span class="mono">#${r.offering_id}</span>` },
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程', render: (r) => `<div class="cell-main">${esc(r.course_name)}</div><div class="cell-sub mono">${esc(r.course_id)} · ${r.credit} 学分 · ${esc(r.course_type)}</div>` },
        { label: '容量', render: (r) => `${r.capacity}` },
        { label: '已选人数', render: (r) => `<span class="badge ${Number(r.enrolled_count) > 0 ? 'blue' : 'gray'}">${r.enrolled_count} 人</span>` },
        { label: '上课安排', render: (r) => `${esc(r.classroom || '—')}<div class="cell-sub">${esc(r.schedule || '')}</div>` },
        { label: '操作', width: '170px', cls: 'actions-cell', render: (r) => `<button class="btn sm primary" data-roster="${r.offering_id}">查看名单 / 录成绩</button>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.teacherOfferings = vals; renderCurrentView(); });
    $all('[data-roster]', content).forEach((btn) => btn.addEventListener('click', () => {
      state.selectedOfferingId = Number(btn.dataset.roster);
      navigate('teacher-roster');
    }));
  }

  async function viewTeacherRoster(content) {
    const offeringId = state.selectedOfferingId;
    if (!offeringId) { navigate('teacher-offerings'); return; }
    const res = await API.get(`/api/teacher/offerings/${offeringId}/roster`);
    const { offering, roster } = res.data;
    content.innerHTML = `
      <button class="back-link" id="btn-back" type="button">← 返回我的教学班</button>
      ${pageHead(`成绩录入 · ${offering.course_name}`, `教学班 #${offering.offering_id} · ${offering.term} · ${offering.course_type} · ${offering.credit} 学分`)}
      <div class="detail-grid">
        <div class="detail-item"><div class="k">任课教师</div><div class="v">${esc(offering.teacher_name)} <span class="cell-sub mono">${esc(offering.teacher_id)}</span></div></div>
        <div class="detail-item"><div class="k">上课安排</div><div class="v" style="font-size:14px">${esc(offering.classroom || '—')} · ${esc(offering.schedule || '—')}</div></div>
        <div class="detail-item"><div class="k">选课人数 / 容量</div><div class="v">${offering.enrolled_count} / ${offering.capacity}</div></div>
        <div class="detail-item"><div class="k">已录成绩人数</div><div class="v">${roster.filter((s) => s.grade !== null && s.grade_status === '正常').length} 人</div></div>
      </div>
      <div class="info-strip blue">
        <span>ℹ</span>
        <div><strong>成绩录入规则（由 sp_input_grade 与触发器保证）：</strong>正常考试需填 0~100 分；缺考按 0 分计为不及格；缓考成绩记为 NULL（未出分）；已出分课程学生不可退选；成绩修改后个人成绩单、班级汇总、排名与学业预警同步更新。</div>
      </div>
      ${roster.length === 0 ? '<div class="card card-pad empty-block"><div class="big">📭</div>该教学班目前还没有学生选课，暂无可录入的成绩。</div>' : `
      <div class="table-wrap"><table>
        <thead><tr><th>学号</th><th>姓名</th><th>班级</th><th>当前成绩</th><th style="width:110px">成绩状态</th><th style="width:110px">录入分数</th><th style="width:90px">操作</th></tr></thead>
        <tbody>
          ${roster.map((s) => `
            <tr data-student="${esc(s.student_id)}">
              <td class="mono">${esc(s.student_id)}</td>
              <td class="cell-main">${esc(s.student_name)}</td>
              <td>${esc(s.class_name)}</td>
              <td>${gradeBadge(s)}</td>
              <td>
                <select class="status-select" data-role="status">
                  ${['正常', '缺考', '缓考'].map((st) => `<option value="${st}" ${s.grade_status === st ? 'selected' : ''}>${st}</option>`).join('')}
                </select>
              </td>
              <td>
                <input class="grade-input" type="number" min="0" max="100" step="0.1"
                  value="${s.grade_status === '正常' && s.grade !== null && s.grade !== undefined ? Number(s.grade).toFixed(1) : ''}"
                  placeholder="0~100" ${s.grade_status === '正常' ? '' : 'disabled'} data-role="grade" />
              </td>
              <td><button class="btn sm primary" type="button" data-save>保存</button></td>
            </tr>`).join('')}
        </tbody>
      </table></div>`}`;
    $('#btn-back', content).addEventListener('click', () => navigate('teacher-offerings'));
    $all('tr[data-student]', content).forEach((tr) => {
      const studentId = tr.dataset.student;
      const statusSelect = $('[data-role="status"]', tr);
      const gradeInput = $('[data-role="grade"]', tr);
      const saveBtn = $('[data-save]', tr);
      statusSelect.addEventListener('change', () => {
        if (statusSelect.value === '正常') {
          gradeInput.disabled = false;
          gradeInput.focus();
        } else {
          gradeInput.disabled = true;
          gradeInput.value = '';
        }
      });
      saveBtn.addEventListener('click', async () => {
        const status = statusSelect.value;
        let grade = null;
        if (status === '正常') {
          const raw = gradeInput.value.trim();
          if (raw === '') {
            toast('状态为「正常」时必须填写 0~100 的成绩（将触发 E301）', 'warn');
            return;
          }
          grade = Number(raw);
          if (Number.isNaN(grade)) { toast('请输入有效的数字成绩', 'warn'); return; }
        }
        saveBtn.disabled = true;
        saveBtn.textContent = '保存中';
        try {
          const result = await API.post('/api/teacher/grades', {
            offering_id: offering.offering_id, student_id: studentId, grade, status
          });
          toast(result.message);
          await renderCurrentView();
        } catch (err) {
          toast(formatError(err), 'error');
          saveBtn.disabled = false;
          saveBtn.textContent = '保存';
        }
      });
    });
  }

  /* ============================ 学生：选课中心 ============================ */
  async function viewStudentEnroll(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.studentEnroll || {};
    const term = f.term || meta.current_term;
    const [offeringsRes, mineRes] = await Promise.all([
      API.get('/api/student/offerings', { term, keyword: f.keyword }),
      API.get('/api/student/enrollments', { term })
    ]);
    const rows = offeringsRes.data;
    const mine = mineRes.data || [];
    const enrolledIds = new Set(mine.map((m) => m.offering_id));
    const termOptions = meta.terms.map((t) => ({ value: t, label: t }));
    content.innerHTML = pageHead('选课中心', '选择学期并浏览可选教学班；选课由数据库存储过程 sp_enroll 在事务中完成校验') +
      `<div class="info-strip blue"><span>ℹ</span><div><strong>选课规则：</strong>每学期选课学分上限 <strong>25 学分</strong>；有先修要求的课程需先通过先修课；教学班容量满后不可选；同一学期不可重复选同一门课；学籍状态须为「在读」。当前学期 <strong>${esc(term)}</strong>，已选 ${mine.length} 门。</div></div>` +
      filterHtml([
        { name: 'term', label: '选课学期', type: 'select', value: term, options: termOptions },
        { name: 'keyword', label: '课程关键字', value: f.keyword, placeholder: '课程名称 / 课程编号 / 教师' }
      ]) +
      tableHtml([
        { label: '教学班', render: (r) => `<span class="mono">#${r.offering_id}</span>` },
        { label: '课程编号', render: (r) => `<span class="mono">${esc(r.course_id)}</span>` },
        { label: '课程名称', render: (r) => `<span class="cell-main">${esc(r.course_name)}</span>` },
        { label: '学分', render: (r) => `${r.credit}` },
        { label: '任课教师', key: 'teacher_name' },
        { label: '上课安排', render: (r) => `${esc(r.classroom || '—')}<div class="cell-sub">${esc(r.schedule || '')}</div>` },
        { label: '容量 / 已选', render: (r) => `${r.capacity} / ${r.enrolled_count}` },
        { label: '剩余名额', render: (r) => {
            const rem = Number(r.remaining);
            return `<span class="badge ${rem <= 0 ? 'red' : rem <= 3 ? 'orange' : 'green'}">${rem} 个</span>`;
          } },
        { label: '状态', render: (r) => {
            if (enrolledIds.has(r.offering_id)) return '<span class="badge blue">已选</span>';
            return Number(r.selectable) ? '<span class="badge green">可选</span>' : '<span class="badge red">已满</span>';
          } },
        { label: '操作', width: '100px', render: (r) => {
            if (enrolledIds.has(r.offering_id)) return '<span class="muted small">已在我的选课</span>';
            const selectable = Number(r.selectable);
            return `<button class="btn sm ${selectable ? 'primary' : ''}" data-enroll="${r.offering_id}" ${selectable ? '' : 'disabled'}>${selectable ? '选课' : '已满'}</button>`;
          } }
      ], rows);
    bindFilter(content, (vals) => {
      filterState.studentEnroll = { term: vals.term || meta.current_term, keyword: vals.keyword || '' };
      renderCurrentView();
    });
    $all('[data-enroll]', content).forEach((btn) => btn.addEventListener('click', async () => {
      btn.disabled = true;
      btn.textContent = '提交中';
      try {
        const result = await API.post('/api/student/enroll', { offering_id: Number(btn.dataset.enroll) });
        toast(result.message);
        await renderCurrentView();
      } catch (err) {
        toast(formatError(err), 'error');
        btn.disabled = false;
        btn.textContent = '选课';
      }
    }));
  }

  /* ============================ 学生：我的选课 ============================ */
  async function viewStudentMine(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.studentMine || {};
    const res = await API.get('/api/student/enrollments', { term: f.term });
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    content.innerHTML = pageHead('我的选课', '查看已选课程、上课安排与成绩状态；未出分的课程可在规定时间内退选（已出分不可退选）') +
      filterHtml([{ name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions }]) +
      tableHtml([
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程', render: (r) => `<div class="cell-main">${esc(r.course_name)}</div><div class="cell-sub mono">${esc(r.course_id)} · ${r.credit} 学分 · ${esc(r.course_type)}</div>` },
        { label: '任课教师', key: 'teacher_name' },
        { label: '上课安排', render: (r) => `${esc(r.classroom || '—')}<div class="cell-sub">${esc(r.schedule || '')}</div>` },
        { label: '成绩', render: (r) => gradeBadge(r) },
        { label: '选课时间', render: (r) => `<span class="cell-sub">${esc(r.enroll_time || '—')}</span>` },
        { label: '操作', width: '120px', render: (r) => {
            if (r.grade === null && r.grade_status === '正常') {
              return `<button class="btn sm danger-ghost" data-drop="${r.offering_id}" data-name="${esc(r.course_name)}">退选</button>`;
            }
            return `<span class="muted small">${r.grade_status === '缓考' ? '缓考已登记' : '已出分不可退'}</span>`;
          } }
      ], rows);
    bindFilter(content, (vals) => { filterState.studentMine = vals; renderCurrentView(); });
    $all('[data-drop]', content).forEach((btn) => btn.addEventListener('click', async () => {
      const ok = await showConfirm(`确定退选「${btn.dataset.name}」吗？退选后将立即释放教学班名额。`, '退选课程');
      if (!ok) return;
      try {
        const result = await API.post('/api/student/drop', { offering_id: Number(btn.dataset.drop) });
        toast(result.message);
        await renderCurrentView();
      } catch (err) { toast(formatError(err), 'error'); }
    }));
  }

  /* ============================ 学生：我的成绩单 ============================ */
  async function viewStudentTranscript(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.studentTranscript || {};
    const res = await API.get('/api/student/transcript', { term: f.term });
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    const graded = rows.filter((r) => r.grade !== null && r.grade !== undefined);
    const passedCredits = rows.filter((r) => r.grade !== null && Number(r.grade) >= 60).reduce((sum, r) => sum + Number(r.credit), 0);
    const attemptedCredits = graded.reduce((sum, r) => sum + Number(r.credit), 0);
    const avgGpa = attemptedCredits > 0
      ? graded.reduce((sum, r) => sum + Number(r.gpa) * Number(r.credit), 0) / attemptedCredits
      : null;
    content.innerHTML = pageHead('我的成绩单', `学号 ${state.user.id} · ${state.user.name} · 数据来自视图 v_student_transcript`,
        '<button class="btn" id="btn-export">导出成绩单 CSV</button>') +
      `<div class="transcript-summary">
        <div class="ts-card"><div class="label">已选课程记录</div><div class="value">${rows.length} 门</div></div>
        <div class="ts-card"><div class="label">已获得学分（成绩 ≥ 60）</div><div class="value" style="color:var(--success)">${passedCredits}</div></div>
        <div class="ts-card"><div class="label">已出分课程平均绩点</div><div class="value" style="color:var(--primary)">${avgGpa === null ? '—' : avgGpa.toFixed(2)}</div></div>
      </div>` +
      filterHtml([{ name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions }]) +
      tableHtml([
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '课程编号', render: (r) => `<span class="mono">${esc(r.course_id)}</span>` },
        { label: '课程名称', render: (r) => `<span class="cell-main">${esc(r.course_name)}</span>` },
        { label: '学分', render: (r) => `${r.credit}` },
        { label: '课程性质', render: (r) => `<span class="badge ${r.course_type === '必修' ? 'blue' : 'orange'}">${esc(r.course_type)}</span>` },
        { label: '任课教师', key: 'teacher_name' },
        { label: '成绩', render: (r) => gradeBadge(r) },
        { label: '成绩状态', render: (r) => `<span class="badge ${r.grade_status === '正常' ? 'gray' : r.grade_status === '缺考' ? 'red' : 'orange'}">${esc(r.grade_status)}</span>` },
        { label: '绩点', render: (r) => r.grade === null ? '—' : moneyLike(r.gpa, 2) }
      ], rows);
    bindFilter(content, (vals) => { filterState.studentTranscript = vals; renderCurrentView(); });
    $('#btn-export', content).addEventListener('click', async () => {
      try {
        const name = await API.download('/api/student/transcript/export' + API.buildQuery({ term: f.term }), '个人成绩单.csv');
        toast('已导出：' + name);
      } catch (err) { toast(formatError(err), 'error'); }
    });
  }

  /* ============================ 学生：我的排名 ============================ */
  async function viewStudentRanking(content) {
    await refreshMeta();
    const meta = state.meta;
    const f = filterState.studentRanking || {};
    const res = await API.get('/api/student/ranking', { term: f.term });
    const rows = res.data;
    const termOptions = [{ value: '', label: '全部学期' }].concat(meta.terms.map((t) => ({ value: t, label: t })));
    content.innerHTML = pageHead('我的课程排名', '基于视图 v_course_ranking 仅显示本人已出分课程在所在教学班的排名（同分并列）') +
      filterHtml([{ name: 'term', label: '学期', type: 'select', value: f.term, options: termOptions }]) +
      tableHtml([
        { label: '学期', render: (r) => `<span class="badge blue">${esc(r.term)}</span>` },
        { label: '教学班编号', render: (r) => `<span class="mono">#${r.offering_id}</span>` },
        { label: '课程名称', render: (r) => `<span class="cell-main">${esc(r.course_name)}</span>` },
        { label: '我的成绩', render: (r) => `<span class="badge ${Number(r.grade) >= 60 ? 'green' : 'red'}">${moneyLike(r.grade, 1)}</span>` },
        { label: '班内排名', render: (r) => `<span class="badge ${r.rank_no === 1 ? 'orange' : 'blue'}">第 ${r.rank_no} 名</span>` }
      ], rows);
    bindFilter(content, (vals) => { filterState.studentRanking = vals; renderCurrentView(); });
  }

  /* ============================ 学生：学业预警状态 ============================ */
  async function viewStudentWarning(content) {
    const res = await API.get('/api/student/warning');
    const data = res.data;
    const record = data.record;
    if (data.warning && record) {
      content.innerHTML = pageHead('学业预警', '查看本人学业预警状态与不及格学分累计情况') +
        `<div class="warning-card">
          <h3 style="color:var(--danger)">⚠ 你已进入学业预警名单</h3>
          <p>系统检测到你的不及格课程学分累计已达到预警阈值（<strong>12 学分</strong>）。请尽快联系辅导员或学业导师制定重修与学习帮扶计划。</p>
          <div class="warning-stats">
            <div><span>学号</span><strong style="font-size:16px;color:var(--text)">${esc(record.student_id)}</strong></div>
            <div><span>姓名 / 班级</span><strong style="font-size:16px;color:var(--text)">${esc(record.student_name)} · ${esc(record.class_name)}</strong></div>
            <div><span>不及格门数</span><strong>${record.failed_courses} 门</strong></div>
            <div><span>不及格学分</span><strong>${record.failed_credits} 学分</strong></div>
            <div><span>加权平均绩点</span><strong>${moneyLike(record.weighted_gpa, 2)}</strong></div>
          </div>
        </div>
        <div class="info-strip orange" style="margin-top:16px"><span>ℹ</span><div>预警口径：不及格课程（成绩 &lt; 60，含缺考按 0 分计）的学分累计 ≥ 12 学分；数据来自数据库视图 <strong>v_academic_warning</strong>，触发预警的同学可关注每学期重修安排。</div></div>`;
    } else {
      content.innerHTML = pageHead('学业预警', '查看本人学业预警状态与不及格学分累计情况') +
        `<div class="warning-card safe">
          <h3 style="color:var(--success)">✓ 当前未触发学业预警</h3>
          <p>你的不及格课程学分累计未达到 12 学分阈值，请继续保持良好的学习状态。</p>
          <div class="warning-stats">
            <div><span>学号</span><strong style="font-size:16px;color:var(--text)">${esc(state.user.id)}</strong></div>
            <div><span>姓名</span><strong style="font-size:16px;color:var(--text)">${esc(state.user.name)}</strong></div>
            <div><span>预警阈值</span><strong>12 学分</strong></div>
          </div>
        </div>
        <div class="info-strip green" style="margin-top:16px"><span>ℹ</span><div>预警口径：不及格课程（成绩 &lt; 60，含缺考按 0 分计）的学分累计 ≥ 12 学分时自动进入预警名单；当前没有你的预警记录。</div></div>`;
    }
  }

  /* ============================ 路由表与启动 ============================ */
  const VIEWS = {
    'admin-dashboard': viewAdminDashboard,
    'admin-classes': viewAdminClasses,
    'admin-students': viewAdminStudents,
    'admin-teachers': viewAdminTeachers,
    'admin-courses': viewAdminCourses,
    'admin-offerings': viewAdminOfferings,
    'admin-summary': viewStaffSummary,
    'admin-warnings': viewStaffWarnings,
    'teacher-offerings': viewTeacherOfferings,
    'teacher-roster': viewTeacherRoster,
    'teacher-summary': viewStaffSummary,
    'teacher-ranking': viewStaffRanking,
    'teacher-warnings': viewStaffWarnings,
    'student-enroll': viewStudentEnroll,
    'student-mine': viewStudentMine,
    'student-transcript': viewStudentTranscript,
    'student-ranking': viewStudentRanking,
    'student-warning': viewStudentWarning
  };

  window.ScApp = {
    onUnauthorized() {
      state.user = null;
      state.token = null;
      toast('登录已失效，请重新登录', 'warn');
      renderLogin();
    },
    reload() { renderCurrentView(); }
  };

  async function boot() {
    const token = API.getToken();
    const user = API.getUser();
    if (token && user) {
      state.token = token;
      state.user = user;
      await enterApp();
    } else {
      renderLogin();
    }
  }

  window.addEventListener('DOMContentLoaded', boot);
})();
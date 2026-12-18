/* ============================================================
   前端 API 封装：统一附加 Bearer Token、解析响应、下载文件
   ============================================================ */
(function () {
  const TOKEN_KEY = 'scm_token';
  const USER_KEY = 'scm_user';

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || '';
  }

  function getUser() {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
    } catch (e) {
      return null;
    }
  }

  function setSession(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function buildQuery(params) {
    if (!params) return '';
    const parts = [];
    Object.keys(params).forEach((key) => {
      const value = params[key];
      if (value === undefined || value === null || value === '') return;
      parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(value));
    });
    return parts.length ? '?' + parts.join('&') : '';
  }

  async function request(method, url, body, options) {
    options = options || {};
    const headers = {};
    const token = getToken();
    if (token) headers['Authorization'] = 'Bearer ' + token;
    let payload;
    if (body !== undefined && body !== null) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(url, { method, headers, body: payload });
    } catch (networkError) {
      const err = new Error('无法连接服务器，请确认后端已启动');
      err.code = 'E_NETWORK';
      throw err;
    }

    const contentType = response.headers.get('content-type') || '';
    let data;
    if (contentType.includes('application/json')) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (response.status === 401 && !options.skipAuthRedirect) {
      clearSession();
      if (window.ScApp && typeof window.ScApp.onUnauthorized === 'function') {
        window.ScApp.onUnauthorized();
      }
      const err = new Error((data && data.message) || '登录已失效，请重新登录');
      err.code = (data && data.code) || 'E401';
      err.status = 401;
      throw err;
    }

    if (!response.ok || (data && typeof data === 'object' && data.code && data.code !== 0)) {
      const err = new Error((data && data.message) || ('请求失败（HTTP ' + response.status + '）'));
      err.code = data && data.code;
      err.status = response.status;
      throw err;
    }
    // 返回统一结构 {code, message, data}
    if (data && typeof data === 'object' && 'data' in data) return data;
    return { code: 0, message: 'ok', data };
  }

  const API = {
    getToken,
    getUser,
    setSession,
    clearSession,
    buildQuery,
    get(url, params, options) {
      return request('GET', url + buildQuery(params), undefined, options);
    },
    post(url, body) {
      return request('POST', url, body || {});
    },
    put(url, body) {
      return request('PUT', url, body || {});
    },
    del(url, params) {
      return request('DELETE', url + buildQuery(params));
    },
    login(account, password) {
      return request('POST', '/api/auth/login', { account, password }, { skipAuthRedirect: true });
    },
    async download(url, fallbackName) {
      const headers = {};
      const token = getToken();
      if (token) headers['Authorization'] = 'Bearer ' + token;
      const response = await fetch(url, { headers });
      if (!response.ok) {
        let message = '下载失败';
        try {
          const data = await response.json();
          message = data.message || message;
        } catch (e) { /* ignore */ }
        throw new Error(message);
      }
      const blob = await response.blob();
      let filename = fallbackName || 'download.csv';
      const disposition = response.headers.get('content-disposition') || '';
      const match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
      if (match && match[1]) {
        try { filename = decodeURIComponent(match[1]); } catch (e) { /* ignore */ }
      }
      const link = document.createElement('a');
      const objectUrl = URL.createObjectURL(blob);
      link.href = objectUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
      return filename;
    }
  };

  window.API = API;
})();
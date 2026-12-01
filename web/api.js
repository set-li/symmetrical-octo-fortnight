/* 统一请求封装：所有页面共用，失败时抛出带后端 detail 的错误 */
window.API = {
  async request(path, options = {}) {
    const opt = { ...options };
    if (opt.body && typeof opt.body !== 'string') {
      opt.body = JSON.stringify(opt.body);
      opt.headers = { 'Content-Type': 'application/json', ...(opt.headers || {}) };
    }
    let res;
    try {
      res = await fetch(path, opt);
    } catch (e) {
      throw new Error('连不上服务器，检查服务是否启动');
    }
    if (!res.ok) {
      let detail = `请求失败 (${res.status})`;
      try {
        const data = await res.json();
        if (data.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      } catch (_) {}
      throw new Error(detail);
    }
    if (res.status === 204) return null;
    return res.json();
  },

  // 订单
  listOrders(params = {}) {
    const q = new URLSearchParams();
    if (params.status) q.set('status', params.status);
    if (params.pickup_date) q.set('pickup_date', params.pickup_date);
    const s = q.toString();
    return this.request('/orders/' + (s ? '?' + s : ''));
  },
  createOrder(data) { return this.request('/orders/', { method: 'POST', body: data }); },
  updateStatus(id, status) { return this.request(`/orders/${id}/status`, { method: 'PATCH', body: { status } }); },
  deleteOrder(id) { return this.request(`/orders/${id}`, { method: 'DELETE' }); },

  // 商品
  listProducts() { return this.request('/products/'); },
  updatePrice(id, price) { return this.request(`/products/${id}/price?price=${price}`, { method: 'PATCH' }); },

  // 看板 / AI
  overview() { return this.request('/stats/overview'); },
  parse(message) { return this.request('/agent/parse', { method: 'POST', body: { message } }); },
  chat(question) { return this.request('/agent/chat', { method: 'POST', body: { question } }); },
};

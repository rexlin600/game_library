/** Axios 全局配置与请求去重 */
export const API_BASE = '/api';

const inflightRequests = {};

export const onceInflight = (key, fn) => {
  if (inflightRequests[key]) return inflightRequests[key];
  const task = Promise.resolve().then(fn).finally(() => {
    if (inflightRequests[key] === task) delete inflightRequests[key];
  });
  inflightRequests[key] = task;
  return task;
};

export const apiFailMsg = (e, fallback) => (
  (e.response && e.response.data && (e.response.data.msg || e.response.data.detail))
  || e.message
  || fallback
);

export function configureAxios(axios) {
  axios.interceptors.response.use(
    (res) => {
      const body = res.data;
      if (body && typeof body === 'object' && Object.prototype.hasOwnProperty.call(body, 'retCode')) {
        if (body.retCode !== 1) {
          const err = new Error(body.msg || '请求失败');
          err.response = res;
          return Promise.reject(err);
        }
        res.data = body.data;
      }
      return res;
    },
    (error) => {
      const body = error.response && error.response.data;
      if (body && typeof body === 'object' && body.msg) {
        error.message = body.msg;
      }
      return Promise.reject(error);
    }
  );
}

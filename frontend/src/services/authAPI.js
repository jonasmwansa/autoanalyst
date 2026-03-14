/**
 * Auth API endpoints
 */

import api from './api'

export const authAPI = {
  login: (email, password) =>
    api.post('/auth/login/', { email, password }),

  register: (data) =>
    api.post('/auth/register/', data),

  logout: () =>
    api.post('/auth/logout/'),

  me: () =>
    api.get('/auth/me/'),

  refreshToken: (refresh) =>
    api.post('/auth/token/refresh/', { refresh }),
}

import { EMPLOYEE_ROLES } from './utils.js';

const TOKEN_KEY = 'hoteltrivago_token';
const USER_KEY = 'hoteltrivago_user';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    localStorage.removeItem(USER_KEY);
    return null;
  }
}

export function saveSession({ token, user }) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  }
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function isAuthenticated() {
  return Boolean(getToken() && getStoredUser());
}

export function isEmployeeRole(role) {
  return EMPLOYEE_ROLES.includes(role);
}

export function hasRole(user, allowedRoles) {
  if (!user || !user.role) return false;
  return allowedRoles.includes(user.role);
}

export function getPortalUrlForRole(role) {
  return isEmployeeRole(role) ? '/employee/' : '/client/';
}

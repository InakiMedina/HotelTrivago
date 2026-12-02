import { clearSession, getToken } from './auth.js';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(
  /\/$/,
  ''
);

export const ENDPOINTS = {
  health: '/health',
  auth: {
    register: '/api/auth/register',
    login: '/api/auth/login',
    logout: '/api/auth/logout',
    me: '/api/auth/me',
    passwordResetRequest: '/api/auth/password-reset/request',
    passwordResetConfirm: '/api/auth/password-reset/confirm',
  },
  rooms: {
    list: '/api/rooms',
    detail: (roomId) => `/api/rooms/${encodeURIComponent(roomId)}`,
  },
  reservations: {
    list: '/api/reservations',
    create: '/api/reservations',
    cancel: (reservationId) =>
      `/api/reservations/${encodeURIComponent(reservationId)}/cancel`,
  },
  adminRooms: {
    list: '/api/admin/rooms',
    create: '/api/admin/rooms',
    update: (roomId) => `/api/admin/rooms/${encodeURIComponent(roomId)}`,
    remove: (roomId) => `/api/admin/rooms/${encodeURIComponent(roomId)}`,
  },
  staff: {
    rooms: '/api/staff/rooms',
    reservations: '/api/staff/reservations',
    checkIn: (reservationId) =>
      `/api/staff/reservations/${encodeURIComponent(reservationId)}/check-in`,
    checkOut: (reservationId) =>
      `/api/staff/reservations/${encodeURIComponent(reservationId)}/check-out`,
  },
  housekeeping: {
    rooms: '/api/housekeeping/rooms',
    start: (roomId) =>
      `/api/housekeeping/rooms/${encodeURIComponent(roomId)}/start`,
    finish: (roomId) =>
      `/api/housekeeping/rooms/${encodeURIComponent(roomId)}/finish`,
  },
  adminStaff: {
    list: '/api/admin/staff',
    payrollHistory: '/api/admin/payroll',
    payrollRun: '/api/admin/payroll/run',
  },
  cards: {
    list: '/api/payment-cards',
    create: '/api/payment-cards',
    remove: (cardId) => `/api/payment-cards/${encodeURIComponent(cardId)}`,
  },
};

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

function buildQuery(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) {
      if (Array.isArray(value)) {
        value.forEach((item) => search.append(key, item));
      } else {
        search.set(key, String(value));
      }
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export async function apiRequest(path, options = {}) {
  const { method = 'GET', body, headers = {}, auth = true } = options;
  const token = auth ? getToken() : null;

  const requestHeaders = {
    Accept: 'application/json',
    ...headers,
  };

  if (body !== undefined && !(body instanceof FormData)) {
    requestHeaders['Content-Type'] = 'application/json';
  }

  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: requestHeaders,
    credentials: 'include',
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
  });

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await response.json()
    : await response.text();

  if (response.status === 401 && auth) {
    clearSession();
  }

  if (!response.ok) {
    const message =
      (typeof data === 'object' &&
        data !== null &&
        (data.error || data.message)) ||
      `HTTP ${response.status}`;
    throw new ApiError(message, response.status, data);
  }

  return data;
}

export function checkHealth() {
  return apiRequest(ENDPOINTS.health, { auth: false });
}

export function registerClient(payload) {
  return apiRequest(ENDPOINTS.auth.register, {
    method: 'POST',
    body: payload,
    auth: false,
  });
}

export function login(email, password) {
  return apiRequest(ENDPOINTS.auth.login, {
    method: 'POST',
    body: { email: String(email).trim(), password },
    auth: false,
  });
}

export function logout() {
  return apiRequest(ENDPOINTS.auth.logout, { method: 'POST' });
}

export function fetchCurrentUser() {
  return apiRequest(ENDPOINTS.auth.me);
}

export function requestPasswordReset(email) {
  return apiRequest(ENDPOINTS.auth.passwordResetRequest, {
    method: 'POST',
    body: { email: String(email).trim() },
    auth: false,
  });
}

export function confirmPasswordReset(token, newPassword) {
  return apiRequest(ENDPOINTS.auth.passwordResetConfirm, {
    method: 'POST',
    body: { token, password: newPassword },
    auth: false,
  });
}

export function fetchRooms(params = {}) {
  return apiRequest(`${ENDPOINTS.rooms.list}${buildQuery(params)}`, {
    auth: false,
  });
}

export function fetchRoomDetail(roomId) {
  return apiRequest(ENDPOINTS.rooms.detail(roomId), { auth: false });
}

export function fetchMyReservations() {
  return apiRequest(ENDPOINTS.reservations.list);
}

export function createReservation(payload) {
  return apiRequest(ENDPOINTS.reservations.create, {
    method: 'POST',
    body: payload,
  });
}

export function fetchPaymentCards() {
  return apiRequest(ENDPOINTS.cards.list);
}

export function createPaymentCard(payload) {
  return apiRequest(ENDPOINTS.cards.create, {
    method: 'POST',
    body: payload,
  });
}

export function cancelReservation(reservationId) {
  return apiRequest(ENDPOINTS.reservations.cancel(reservationId), {
    method: 'POST',
  });
}

export function createRoomType(payload) {
  return apiRequest(ENDPOINTS.adminRooms.create, {
    method: 'POST',
    body: payload,
  });
}

export function updateRoomType(roomId, payload) {
  return apiRequest(ENDPOINTS.adminRooms.update(roomId), {
    method: 'PUT',
    body: payload,
  });
}

export function deleteRoomType(roomId) {
  return apiRequest(ENDPOINTS.adminRooms.remove(roomId), {
    method: 'DELETE',
  });
}

export function fetchStaffRooms(params = {}) {
  return apiRequest(`${ENDPOINTS.staff.rooms}${buildQuery(params)}`);
}

export function fetchStaffReservations(params = {}) {
  return apiRequest(`${ENDPOINTS.staff.reservations}${buildQuery(params)}`);
}

export function staffCheckIn(reservationId, payload = {}) {
  return apiRequest(ENDPOINTS.staff.checkIn(reservationId), {
    method: 'POST',
    body: payload,
  });
}

export function staffCheckOut(reservationId, payload = {}) {
  return apiRequest(ENDPOINTS.staff.checkOut(reservationId), {
    method: 'POST',
    body: payload,
  });
}

export function fetchHousekeepingRooms(status = 'needs_cleaning') {
  return apiRequest(
    `${ENDPOINTS.housekeeping.rooms}${buildQuery({ status })}`
  );
}

export function startHousekeepingRoom(roomId) {
  return apiRequest(ENDPOINTS.housekeeping.start(roomId), { method: 'POST' });
}

export function finishHousekeepingRoom(roomId) {
  return apiRequest(ENDPOINTS.housekeeping.finish(roomId), { method: 'POST' });
}

export function fetchAdminStaff(params = {}) {
  return apiRequest(`${ENDPOINTS.adminStaff.list}${buildQuery(params)}`);
}

export function fetchPayrollHistory() {
  return apiRequest(ENDPOINTS.adminStaff.payrollHistory);
}

export function runPayroll() {
  return apiRequest(ENDPOINTS.adminStaff.payrollRun, { method: 'POST' });
}

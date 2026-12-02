import {
  checkHealth,
  createRoomType,
  deleteRoomType,
  fetchAdminStaff,
  fetchHousekeepingRooms,
  fetchPayrollHistory,
  fetchRooms,
  fetchStaffReservations,
  fetchStaffRooms,
  finishHousekeepingRoom,
  login,
  logout,
  runPayroll,
  staffCheckIn,
  staffCheckOut,
  startHousekeepingRoom,
  updateRoomType,
} from '../shared/api.js';
import {
  clearSession,
  getStoredUser,
  hasRole,
  isEmployeeRole,
  saveSession,
} from '../shared/auth.js';
import {
  escapeHtml,
  formatAmenities,
  formatMxnFromRoom,
  getDisplayName,
  getRoleLabel,
  getRoomPricePesos,
  getRoomTypeLabel,
} from '../shared/utils.js';

const SECTION_ROLES = {
  'room-management': ['admin'],
  'check-in': ['booking_staff', 'admin'],
  housekeeping: ['cleaning_staff', 'booking_staff', 'admin'],
  staff: ['admin'],
};

const SEED_USERS = {
  'admin@example.com': {
    password: 'AdminPass123',
    user: {
      _id: '000000000000000000000003',
      email: 'admin@example.com',
      role: 'admin',
      first_name: 'Hotel',
      last_name: 'Admin',
    },
  },
  'booking1@example.com': {
    password: 'Booking1Pass',
    user: {
      _id: '000000000000000000000004',
      email: 'booking1@example.com',
      role: 'booking_staff',
      first_name: 'Booking Staff',
      last_name: 'One',
    },
  },
  'cleaning1@example.com': {
    password: 'Cleaning1Pass',
    user: {
      _id: '000000000000000000000005',
      email: 'cleaning1@example.com',
      role: 'cleaning_staff',
      first_name: 'Cleaning Staff',
      last_name: 'One',
    },
  },
  'client1@example.com': {
    password: 'Client1Pass',
    user: {
      _id: '000000000000000000000001',
      email: 'client1@example.com',
      role: 'user',
      first_name: 'Client',
      last_name: 'One',
    },
  },
};

const state = {
  previewMode: false,
  editingRoomId: null,
  housekeepingFilter: 'needs_cleaning',
  seedRooms: [
    {
      _id: 'R-001',
      name: 'Standard Double',
      room_type: 'double',
      description:
        'A comfortable room with one queen bed for up to two guests.',
      price_cents: 100000,
      amenities: ['wifi'],
      photos: [
        { url: '/images/rooms/r-001-1.jpg', alt: 'Standard Double, photo 1' },
      ],
      max_guests: 2,
      bed_configuration: '1 Queen Bed',
      active: true,
    },
    {
      _id: 'R-002',
      name: 'Deluxe Double',
      room_type: 'double',
      description:
        'A spacious room with two double beds and a private balcony.',
      price_cents: 150000,
      amenities: ['wifi', 'balcony'],
      photos: [
        { url: '/images/rooms/r-002-1.jpg', alt: 'Deluxe Double, photo 1' },
        { url: '/images/rooms/r-002-2.jpg', alt: 'Deluxe Double, photo 2' },
        { url: '/images/rooms/r-002-3.jpg', alt: 'Deluxe Double, photo 3' },
      ],
      max_guests: 4,
      bed_configuration: '2 Double Beds',
      active: true,
    },
    {
      _id: 'R-003',
      name: 'Junior Suite',
      room_type: 'suite',
      description: 'A suite with one king bed, a sofa bed and a minibar.',
      price_cents: 200000,
      amenities: ['wifi', 'minibar'],
      photos: [
        { url: '/images/rooms/r-003-1.jpg', alt: 'Junior Suite, photo 1' },
      ],
      max_guests: 4,
      bed_configuration: '1 King Bed + Sofa Bed',
      active: true,
    },
    {
      _id: 'R-004',
      name: 'Master Suite',
      room_type: 'suite',
      description:
        'Our largest suite, with a king bed, two single beds, a balcony and a minibar.',
      price_cents: 250000,
      amenities: ['wifi', 'balcony', 'minibar'],
      photos: [
        { url: '/images/rooms/r-004-1.jpg', alt: 'Master Suite, photo 1' },
      ],
      max_guests: 4,
      bed_configuration: '1 King Bed + 2 Single Beds',
      active: true,
    },
    {
      _id: 'R-005',
      name: 'Single',
      room_type: 'single',
      description:
        'A compact room with one single bed, ideal for solo travelers.',
      price_cents: 45000,
      amenities: ['wifi'],
      photos: [{ url: '/images/rooms/r-005-1.jpg', alt: 'Single, photo 1' }],
      max_guests: 1,
      bed_configuration: '1 Single Bed',
      active: true,
    },
  ],
  seedUnits: [
    {
      _id: '101',
      floor: 1,
      room_type_id: 'R-005',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '201',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '202',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'occupied',
      cleanliness: 'dirty',
      out_of_order: false,
      guest_name: 'Client One',
    },
    {
      _id: '203',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'vacant',
      cleanliness: 'dirty',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '204',
      floor: 2,
      room_type_id: 'R-001',
      occupancy: 'occupied',
      cleanliness: 'cleaning',
      out_of_order: false,
      guest_name: 'Client Two',
    },
    {
      _id: '301',
      floor: 3,
      room_type_id: 'R-002',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '401',
      floor: 4,
      room_type_id: 'R-003',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
    {
      _id: '501',
      floor: 5,
      room_type_id: 'R-004',
      occupancy: 'vacant',
      cleanliness: 'clean',
      out_of_order: false,
      guest_name: '',
    },
  ],
  seedStaff: [
    {
      _id: '000000000000000000000004',
      name: 'Booking Staff One',
      email: 'booking1@example.com',
      role: 'booking_staff',
      hourly_rate: 120,
      hours_worked: 32,
      metric_label: 'Check-ins completed',
      metric_value: 14,
      status: 'active',
    },
    {
      _id: '000000000000000000000005',
      name: 'Cleaning Staff One',
      email: 'cleaning1@example.com',
      role: 'cleaning_staff',
      hourly_rate: 90,
      hours_worked: 28,
      metric_label: 'Rooms cleaned',
      metric_value: 21,
      status: 'active',
    },
  ],
};

const appRoot = document.getElementById('app-root');
const statusPill = document.querySelector('[data-testid="backend-status"]');
const previewBtn = document.querySelector(
  '[data-testid="toggle-preview-mode"]'
);
const userBadge = document.querySelector('[data-testid="employee-user-badge"]');
const logoutBtn = document.querySelector('[data-testid="employee-logout-btn"]');
const navLinks = {
  'room-management': document.querySelector(
    '[data-testid="nav-room-management"]'
  ),
  'check-in': document.querySelector('[data-testid="nav-check-in"]'),
  housekeeping: document.querySelector('[data-testid="nav-housekeeping"]'),
  staff: document.querySelector('[data-testid="nav-staff"]'),
};

function getDefaultSectionForUser(user) {
  if (!user) return 'login';
  if (user.role === 'admin') return 'room-management';
  if (user.role === 'booking_staff') return 'check-in';
  if (user.role === 'cleaning_staff') return 'housekeeping';
  return 'access-denied';
}

function getRoute() {
  const hash = window.location.hash.replace(/^#/, '');
  return hash || 'dashboard';
}

function navigate(hash) {
  window.location.hash = hash;
}

function syncHeader(activeRoute) {
  const user = getStoredUser();
  const loggedIn = Boolean(user);

  userBadge.hidden = !loggedIn;
  logoutBtn.hidden = !loggedIn;

  if (loggedIn) {
    userBadge.textContent = `${getDisplayName(user)} (${getRoleLabel(user.role)})`;
  }

  Object.entries(navLinks).forEach(([section, linkEl]) => {
    if (!linkEl) return;
    const allowed = loggedIn && hasRole(user, SECTION_ROLES[section]);
    linkEl.hidden = !allowed;
    linkEl.classList.toggle('active', activeRoute === section);
  });

  previewBtn.textContent = state.previewMode
    ? 'Mode: Seed Preview'
    : 'Mode: Live API';
}

async function initHealthCheck() {
  try {
    const res = await checkHealth();
    if (res?.status === 'ok') {
      statusPill.textContent = 'API: Online';
      statusPill.className = 'status-pill ok';
      return;
    }
    throw new Error('Unexpected health response');
  } catch {
    statusPill.textContent = 'API: Offline';
    statusPill.className = 'status-pill error';
  }
}

function renderLoginView() {
  appRoot.innerHTML = `
    <section class="card auth-card" data-testid="employee-login-view">
      <h1>Employee Portal Log In</h1>
      <p class="muted">Authorized hotel staff and administrators only.</p>
      <div data-testid="employee-login-error" class="alert alert-error" hidden></div>

      <form id="employee-login-form" class="stack" novalidate data-testid="employee-login-form">
        <div class="field">
          <label for="emp-email">Work Email</label>
          <input id="emp-email" name="email" type="email" autocomplete="email" data-testid="employee-login-email" />
        </div>
        <div class="field">
          <label for="emp-password">Password</label>
          <input id="emp-password" name="password" type="password" autocomplete="current-password" data-testid="employee-login-password" />
        </div>
        <button type="submit" class="btn btn-primary" data-testid="employee-login-submit">
          Sign In to Staff Portal
        </button>
      </form>

      ${
        state.previewMode
          ? `
        <div class="alert alert-info" style="margin-top: 1rem;">
          <strong>Seed Preview Accounts:</strong><br />
          Admin: <code>admin@example.com</code> / <code>AdminPass123</code><br />
          Booking: <code>booking1@example.com</code> / <code>Booking1Pass</code><br />
          Cleaning: <code>cleaning1@example.com</code> / <code>Cleaning1Pass</code><br />
          Client (denied test): <code>client1@example.com</code> / <code>Client1Pass</code>
        </div>
      `
          : ''
      }
    </section>
  `;

  const form = document.getElementById('employee-login-form');
  const errorBox = document.querySelector(
    '[data-testid="employee-login-error"]'
  );

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    errorBox.hidden = true;

    const fd = new FormData(form);
    const email = String(fd.get('email') || '')
      .trim()
      .toLowerCase();
    const password = String(fd.get('password') || '');

    if (!email || !password) {
      errorBox.textContent = 'Invalid email or password';
      errorBox.hidden = false;
      return;
    }

    if (state.previewMode) {
      const record = SEED_USERS[email];
      if (!record || record.password !== password) {
        errorBox.textContent = 'Invalid email or password';
        errorBox.hidden = false;
        return;
      }
      saveSession({
        token: `preview-token-${record.user.role}`,
        user: record.user,
      });
      navigate(`#${getDefaultSectionForUser(record.user)}`);
      return;
    }

    try {
      const res = await login(email, password);
      const user = res.user || res;
      const token = res.token || res.access_token || 'session-cookie';
      saveSession({ token, user });
      navigate(`#${getDefaultSectionForUser(user)}`);
    } catch (err) {
      errorBox.textContent =
        err.status === 401 ? 'Invalid email or password' : err.message;
      errorBox.hidden = false;
    }
  });
}

function renderAccessDeniedView(sectionName, user) {
  appRoot.innerHTML = `
    <section class="card" data-testid="access-denied">
      <h1>Access Denied</h1>
      <p>
        Your role (<strong>${escapeHtml(getRoleLabel(user?.role || 'anonymous'))}</strong>)
        does not have permission to open <strong>${escapeHtml(sectionName)}</strong>.
      </p>
      <div class="inline-actions">
        ${
          isEmployeeRole(user?.role)
            ? `<a href="#${escapeHtml(getDefaultSectionForUser(user))}" class="btn btn-primary">Go to My Workspace</a>`
            : `<a href="/client/" class="btn btn-primary">Return to Client Portal</a>`
        }
      </div>
    </section>
  `;
}

function getNextRoomId(rooms) {
  const nums = rooms
    .map((r) => Number(String(r._id || r.id || '').replace(/^R-/i, '')))
    .filter((n) => !Number.isNaN(n));
  const next = (nums.length ? Math.max(...nums) : 0) + 1;
  return `R-${String(next).padStart(3, '0')}`;
}

async function loadRoomTypes() {
  if (state.previewMode) {
    return state.seedRooms.filter((r) => r.active !== false);
  }
  const data = await fetchRooms();
  const list = Array.isArray(data) ? data : data.rooms || data.items || [];
  return list.filter((r) => r.active !== false);
}

async function renderRoomManagementView() {
  let rooms = [];
  let loadError = '';

  try {
    rooms = await loadRoomTypes();
  } catch (err) {
    loadError = `Could not load room catalog (${err.message}). Toggle "Mode: Seed Preview" to test offline.`;
  }

  const editingRoom = state.editingRoomId
    ? rooms.find((r) => (r._id || r.id) === state.editingRoomId) || null
    : null;

  appRoot.innerHTML = `
    <section class="card" data-testid="room-management-view">
      <div class="row-between">
        <div>
          <h1>Room Management</h1>
          <p class="muted">Create, update, or logically deactivate room categories (FR-14).</p>
        </div>
      </div>

      ${loadError ? `<div class="alert alert-error">${escapeHtml(loadError)}</div>` : ''}
      <div data-testid="room-mgmt-error" class="alert alert-error" hidden></div>
      <div data-testid="room-mgmt-success" class="alert alert-success" hidden></div>

      <form id="room-crud-form" class="stack" novalidate data-testid="room-crud-form">
        <div class="form-grid">
          <div class="field">
            <label for="rm-name">Category Name</label>
            <input id="rm-name" name="name" type="text" value="${escapeHtml(editingRoom?.name || '')}" data-testid="rm-input-name" />
          </div>
          <div class="field">
            <label for="rm-type">Room Type</label>
            <select id="rm-type" name="room_type" data-testid="rm-select-type">
              <option value="single" ${editingRoom?.room_type === 'single' ? 'selected' : ''}>Single</option>
              <option value="double" ${!editingRoom || editingRoom?.room_type === 'double' ? 'selected' : ''}>Double</option>
              <option value="suite" ${editingRoom?.room_type === 'suite' ? 'selected' : ''}>Suite</option>
            </select>
          </div>
          <div class="field">
            <label for="rm-price">Price / Night (MXN)</label>
            <input id="rm-price" name="price" type="number" min="1" step="1" value="${escapeHtml(editingRoom ? getRoomPricePesos(editingRoom) : '')}" data-testid="rm-input-price" />
          </div>
          <div class="field">
            <label for="rm-guests">Max Guests (1–10)</label>
            <input id="rm-guests" name="max_guests" type="number" min="1" max="10" value="${escapeHtml(editingRoom?.max_guests || 2)}" data-testid="rm-input-max-guests" />
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label for="rm-beds">Bed Configuration</label>
            <input id="rm-beds" name="bed_configuration" type="text" value="${escapeHtml(editingRoom?.bed_configuration || '')}" placeholder="e.g. 1 Queen Bed" data-testid="rm-input-beds" />
          </div>
          <div class="field">
            <label for="rm-photo">Photo URL</label>
            <input id="rm-photo" name="photo_url" type="text" value="${escapeHtml(editingRoom?.photos?.[0]?.url || '/images/rooms/r-001-1.jpg')}" data-testid="rm-input-photo" />
          </div>
        </div>

        <div class="field">
          <label for="rm-desc">Description</label>
          <textarea id="rm-desc" name="description" rows="2" data-testid="rm-input-description">${escapeHtml(editingRoom?.description || '')}</textarea>
        </div>

        <div class="row-between">
          <div class="checkbox-group" data-testid="rm-amenities">
            <label><input type="checkbox" name="amenities" value="wifi" ${!editingRoom || editingRoom.amenities?.includes('wifi') ? 'checked' : ''} /> Wi-Fi</label>
            <label><input type="checkbox" name="amenities" value="balcony" ${editingRoom?.amenities?.includes('balcony') ? 'checked' : ''} /> Balcony</label>
            <label><input type="checkbox" name="amenities" value="minibar" ${editingRoom?.amenities?.includes('minibar') ? 'checked' : ''} /> Minibar</label>
          </div>
          <div class="inline-actions">
            ${
              editingRoom
                ? `<button type="button" class="btn btn-secondary" id="cancel-edit-btn">Cancel Edit</button>`
                : ''
            }
            <button type="submit" class="btn btn-primary" data-testid="rm-submit-btn">
              ${editingRoom ? `Save Changes (${escapeHtml(editingRoom._id || editingRoom.id)})` : 'Create Room Category'}
            </button>
          </div>
        </div>
      </form>
    </section>

    <section class="card">
      <h2>Active Room Categories (${rooms.length})</h2>
      <div class="table-wrap">
        <table data-testid="room-management-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Type</th>
              <th>Price</th>
              <th>Amenities</th>
              <th>Max Guests</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${
              rooms.length === 0
                ? '<tr><td colspan="7" class="muted">No active room categories loaded.</td></tr>'
                : rooms
                    .map((room) => {
                      const id = escapeHtml(room._id || room.id);
                      return `
                        <tr data-testid="rm-row-${id}">
                          <td><code>${id}</code></td>
                          <td>${escapeHtml(room.name)}</td>
                          <td>${escapeHtml(getRoomTypeLabel(room.room_type))}</td>
                          <td>${escapeHtml(formatMxnFromRoom(room))}</td>
                          <td>${escapeHtml(formatAmenities(room.amenities))}</td>
                          <td>${escapeHtml(room.max_guests || 1)}</td>
                          <td>
                            <div class="inline-actions">
                              <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${id}" data-testid="rm-edit-${id}">Edit</button>
                              <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${id}" data-testid="rm-delete-${id}">Delete</button>
                            </div>
                          </td>
                        </tr>
                      `;
                    })
                    .join('')
            }
          </tbody>
        </table>
      </div>
    </section>
  `;

  const errorBox = document.querySelector('[data-testid="room-mgmt-error"]');
  const successBox = document.querySelector(
    '[data-testid="room-mgmt-success"]'
  );
  const cancelBtn = document.getElementById('cancel-edit-btn');

  if (cancelBtn) {
    cancelBtn.addEventListener('click', () => {
      state.editingRoomId = null;
      renderRoomManagementView();
    });
  }

  document
    .getElementById('room-crud-form')
    .addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      successBox.hidden = true;

      const fd = new FormData(event.target);
      const name = String(fd.get('name') || '').trim();
      const roomType = String(fd.get('room_type') || '');
      const price = Number(fd.get('price'));
      const maxGuests = Number(fd.get('max_guests'));
      const bedConfig = String(fd.get('bed_configuration') || '').trim();
      const description = String(fd.get('description') || '').trim();
      const photoUrl = String(fd.get('photo_url') || '').trim();
      const amenities = fd.getAll('amenities');

      if (!name || name.length > 80) {
        errorBox.textContent = 'Name is required (1–80 characters).';
        errorBox.hidden = false;
        return;
      }
      if (!['single', 'double', 'suite'].includes(roomType)) {
        errorBox.textContent = 'Invalid room type.';
        errorBox.hidden = false;
        return;
      }
      if (Number.isNaN(price) || price <= 0) {
        errorBox.textContent = 'Price must be greater than 0.';
        errorBox.hidden = false;
        return;
      }

      const payload = {
        name,
        room_type: roomType,
        price_cents: Math.round(price * 100),
        max_guests: Math.min(10, Math.max(1, maxGuests || 1)),
        bed_configuration: bedConfig,
        description,
        amenities,
        photos: photoUrl ? [{ url: photoUrl, alt: `${name}, photo 1` }] : [],
      };

      try {
        if (state.previewMode) {
          if (state.editingRoomId) {
            const idx = state.seedRooms.findIndex(
              (r) => r._id === state.editingRoomId
            );
            if (idx >= 0) {
              state.seedRooms[idx] = { ...state.seedRooms[idx], ...payload };
            }
            state.editingRoomId = null;
          } else {
            state.seedRooms.push({
              _id: getNextRoomId(state.seedRooms),
              active: true,
              ...payload,
            });
          }
          await renderRoomManagementView();
          return;
        }

        if (state.editingRoomId) {
          await updateRoomType(state.editingRoomId, payload);
          state.editingRoomId = null;
        } else {
          await createRoomType(payload);
        }
        await renderRoomManagementView();
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });

  document.querySelectorAll('[data-action="edit"]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.editingRoomId = btn.dataset.id;
      renderRoomManagementView();
    });
  });

  document.querySelectorAll('[data-action="delete"]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const id = btn.dataset.id;
      errorBox.hidden = true;
      try {
        if (state.previewMode) {
          const target = state.seedRooms.find((r) => r._id === id);
          if (target) target.active = false;
        } else {
          await deleteRoomType(id);
        }
        if (state.editingRoomId === id) state.editingRoomId = null;
        await renderRoomManagementView();
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });
  });
}

function isRoomAssignable(unit) {
  return (
    unit.occupancy === 'vacant' &&
    unit.cleanliness === 'clean' &&
    unit.out_of_order !== true
  );
}

function getCleanlinessBadgeClass(cleanliness) {
  if (cleanliness === 'clean') return 'badge-clean';
  if (cleanliness === 'cleaning') return 'badge-cleaning';
  return 'badge-dirty';
}

function getUnitId(unit) {
  return unit._id || unit.id || '';
}

async function renderCheckInView() {
  let units = state.seedUnits;
  let reservations = [];
  let loadError = '';

  if (!state.previewMode) {
    try {
      const [roomsData, resData] = await Promise.all([
        fetchStaffRooms(),
        fetchStaffReservations(),
      ]);
      units = Array.isArray(roomsData) ? roomsData : roomsData?.rooms || [];
      reservations = Array.isArray(resData)
        ? resData
        : resData?.reservations || [];
    } catch (err) {
      units = [];
      loadError = err.message;
    }
  }

  appRoot.innerHTML = `
    <section class="card" data-testid="check-in-view">
      <h1>Check-in &amp; Physical Room Assignment</h1>
      <p class="muted">
        Check-in window: 3:00 PM – 10:00 PM &middot; Check-out window: 7:00 AM – 1:00 PM.
        A physical room is assignable only when <strong>vacant</strong> and <strong>clean</strong> (BR-38).
      </p>

      ${loadError ? `<div class="alert alert-error" data-testid="checkin-load-error">${escapeHtml(loadError)}</div>` : ''}
      <div data-testid="checkin-error" class="alert alert-error" hidden></div>
      <div data-testid="checkin-success" class="alert alert-success" hidden></div>

      <form id="assign-room-form" class="form-grid" novalidate data-testid="assign-room-form">
        <div class="field">
          <label for="ci-guest">Reservation ID / Guest</label>
          <input id="ci-guest" name="guest_name" type="text" placeholder="e.g. RES-001" data-testid="ci-input-guest" />
        </div>
        <div class="field">
          <label for="ci-unit">Physical Room Number</label>
          <select id="ci-unit" name="unit_id" data-testid="ci-select-unit">
            ${units
              .map((u) => {
                const uid = escapeHtml(getUnitId(u));
                return `
              <option value="${uid}">
                Room ${uid} (${escapeHtml(u.room_type_id)} — ${escapeHtml(u.occupancy)} / ${escapeHtml(u.cleanliness)})
              </option>
            `;
              })
              .join('')}
          </select>
        </div>
        <button type="submit" class="btn btn-primary" data-testid="ci-assign-btn">
          Assign Room &amp; Check In
        </button>
      </form>
    </section>

    <section class="card">
      <h2>Physical Room Units</h2>
      <div class="table-wrap">
        <table data-testid="checkin-units-table">
          <thead>
            <tr>
              <th>Room</th>
              <th>Floor</th>
              <th>Category</th>
              <th>Occupancy</th>
              <th>Cleanliness</th>
              <th>Assignable</th>
              <th>Current Guest / Reservation</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${
              units.length === 0
                ? '<tr><td colspan="8" class="muted">No physical room units loaded.</td></tr>'
                : units
                    .map((u) => {
                      const assignable = isRoomAssignable(u);
                      const id = escapeHtml(getUnitId(u));
                      const activeRes = reservations.find(
                        (r) =>
                          r.status === 'checked_in' &&
                          (r.room_unit_id === id ||
                            r.room_id === id ||
                            (r.room_units || []).includes(id))
                      );
                      const resId = activeRes
                        ? escapeHtml(activeRes.id || activeRes._id)
                        : '';
                      return `
                  <tr data-testid="unit-row-${id}">
                    <td><strong>${id}</strong></td>
                    <td>${escapeHtml(u.floor)}</td>
                    <td><code>${escapeHtml(u.room_type_id)}</code></td>
                    <td>${escapeHtml(u.occupancy)}</td>
                    <td><span class="badge ${getCleanlinessBadgeClass(u.cleanliness)}">${escapeHtml(u.cleanliness)}</span></td>
                    <td>${assignable ? 'Yes' : 'No'}</td>
                    <td>${escapeHtml(u.guest_name || resId || '—')}</td>
                    <td>
                      ${
                        u.occupancy === 'occupied'
                          ? `<button type="button" class="btn btn-secondary btn-sm" data-checkout-unit="${id}" data-reservation-id="${resId}" data-testid="checkout-btn-${id}">Check Out</button>`
                          : '<span class="muted">—</span>'
                      }
                    </td>
                  </tr>
                `;
                    })
                    .join('')
            }
          </tbody>
        </table>
      </div>
    </section>
  `;

  const errorBox = document.querySelector('[data-testid="checkin-error"]');
  const successBox = document.querySelector('[data-testid="checkin-success"]');

  document
    .getElementById('assign-room-form')
    .addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      successBox.hidden = true;

      const fd = new FormData(event.target);
      const reservationOrGuest = String(fd.get('guest_name') || '').trim();
      const unitId = String(fd.get('unit_id') || '');
      const unit = units.find((u) => getUnitId(u) === unitId);

      if (!reservationOrGuest) {
        errorBox.textContent = 'Guest name or reservation ID is required.';
        errorBox.hidden = false;
        return;
      }
      if (!unit) {
        errorBox.textContent = 'Selected physical room does not exist.';
        errorBox.hidden = false;
        return;
      }
      if (!isRoomAssignable(unit)) {
        errorBox.textContent = `Assignment rejected: room ${getUnitId(unit)} is ${unit.occupancy} and ${unit.cleanliness}. Room must be vacant and clean (BR-38).`;
        errorBox.hidden = false;
        return;
      }

      if (state.previewMode) {
        unit.occupancy = 'occupied';
        unit.cleanliness = 'dirty';
        unit.guest_name = reservationOrGuest;
        await renderCheckInView();
        const updatedSuccess = document.querySelector(
          '[data-testid="checkin-success"]'
        );
        updatedSuccess.textContent = `Room ${getUnitId(unit)} assigned to ${reservationOrGuest}. Occupied room transitioned to dirty (BR-33).`;
        updatedSuccess.hidden = false;
        return;
      }

      try {
        await staffCheckIn(reservationOrGuest, {
          room_id: unitId,
          room_unit_id: unitId,
        });
        await renderCheckInView();
        const updatedSuccess = document.querySelector(
          '[data-testid="checkin-success"]'
        );
        updatedSuccess.textContent = `Room ${unitId} assigned successfully.`;
        updatedSuccess.hidden = false;
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });

  document.querySelectorAll('[data-checkout-unit]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const unitId = btn.dataset.checkoutUnit;
      const reservationId = btn.dataset.reservationId;
      errorBox.hidden = true;

      if (state.previewMode) {
        const unit = state.seedUnits.find((u) => u._id === unitId);
        if (!unit) return;
        unit.occupancy = 'vacant';
        unit.guest_name = '';
        if (unit.cleanliness !== 'cleaning') {
          unit.cleanliness = 'dirty';
        }
        await renderCheckInView();
        return;
      }

      if (!reservationId) {
        errorBox.textContent = `No active reservation linked to room ${unitId}.`;
        errorBox.hidden = false;
        return;
      }

      try {
        await staffCheckOut(reservationId, {
          room_id: unitId,
          room_unit_id: unitId,
        });
        await renderCheckInView();
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });
  });
}

async function renderHousekeepingView(user) {
  const canUpdate = hasRole(user, ['cleaning_staff', 'admin']);
  let visibleUnits = [];
  let loadError = '';

  if (state.previewMode) {
    if (state.housekeepingFilter === 'needs_cleaning') {
      visibleUnits = state.seedUnits.filter((u) => u.cleanliness === 'dirty');
    } else if (state.housekeepingFilter === 'cleaning') {
      visibleUnits = state.seedUnits.filter(
        (u) => u.cleanliness === 'cleaning'
      );
    } else {
      visibleUnits = state.seedUnits;
    }
  } else {
    try {
      const data = await fetchHousekeepingRooms(state.housekeepingFilter);
      visibleUnits = Array.isArray(data) ? data : data?.rooms || [];
    } catch (err) {
      loadError = err.message;
    }
  }

  appRoot.innerHTML = `
    <section class="card" data-testid="housekeeping-view">
      <div class="row-between">
        <div>
          <h1>Housekeeping Queue</h1>
          <p class="muted">
            Occupied rooms remain dirty until check-out and cleaning are both complete (BR-33, ST-4).
          </p>
        </div>
        <div class="inline-actions">
          <button
            type="button"
            class="btn btn-sm ${state.housekeepingFilter === 'needs_cleaning' ? 'btn-primary' : 'btn-secondary'}"
            id="hk-filter-dirty"
            data-testid="hk-filter-dirty"
          >
            Needs Cleaning
          </button>
          <button
            type="button"
            class="btn btn-sm ${state.housekeepingFilter === 'cleaning' ? 'btn-primary' : 'btn-secondary'}"
            id="hk-filter-cleaning"
            data-testid="hk-filter-cleaning"
          >
            In Progress
          </button>
          <button
            type="button"
            class="btn btn-sm ${state.housekeepingFilter === 'all' ? 'btn-primary' : 'btn-secondary'}"
            id="hk-filter-all"
            data-testid="hk-filter-all"
          >
            All Rooms
          </button>
        </div>
      </div>

      ${loadError ? `<div class="alert alert-error" data-testid="hk-error">${escapeHtml(loadError)}</div>` : ''}
      <div data-testid="hk-action-error" class="alert alert-error" hidden></div>

      ${
        !canUpdate
          ? `<div class="alert alert-info" data-testid="hk-readonly-notice">View-only mode for Booking Staff. Only Cleaning Staff and Administrators can update housekeeping status.</div>`
          : ''
      }

      <div class="table-wrap">
        <table data-testid="housekeeping-table">
          <thead>
            <tr>
              <th>Room</th>
              <th>Floor</th>
              <th>Occupancy</th>
              <th>Cleanliness</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${
              visibleUnits.length === 0
                ? '<tr><td colspan="5" class="muted">No rooms in this housekeeping view.</td></tr>'
                : visibleUnits
                    .map((u) => {
                      const id = escapeHtml(getUnitId(u));
                      return `
                        <tr data-testid="hk-row-${id}">
                          <td><strong>${id}</strong></td>
                          <td>${escapeHtml(u.floor)}</td>
                          <td>${escapeHtml(u.occupancy)}</td>
                          <td><span class="badge ${getCleanlinessBadgeClass(u.cleanliness)}" data-testid="hk-status-${id}">${escapeHtml(u.cleanliness)}</span></td>
                          <td>
                            ${
                              !canUpdate
                                ? '<span class="muted">View only</span>'
                                : `
                              <div class="inline-actions">
                                <button
                                  type="button"
                                  class="btn btn-secondary btn-sm"
                                  data-hk-action="start"
                                  data-unit="${id}"
                                  data-testid="hk-start-${id}"
                                  ${u.cleanliness !== 'dirty' ? 'disabled' : ''}
                                >
                                  Start Cleaning
                                </button>
                                <button
                                  type="button"
                                  class="btn btn-primary btn-sm"
                                  data-hk-action="finish"
                                  data-unit="${id}"
                                  data-testid="hk-finish-${id}"
                                  ${u.cleanliness !== 'cleaning' ? 'disabled' : ''}
                                >
                                  Mark Complete
                                </button>
                              </div>
                            `
                            }
                          </td>
                        </tr>
                      `;
                    })
                    .join('')
            }
          </tbody>
        </table>
      </div>
    </section>
  `;

  document.getElementById('hk-filter-dirty').addEventListener('click', () => {
    state.housekeepingFilter = 'needs_cleaning';
    renderHousekeepingView(user);
  });

  document
    .getElementById('hk-filter-cleaning')
    .addEventListener('click', () => {
      state.housekeepingFilter = 'cleaning';
      renderHousekeepingView(user);
    });

  document.getElementById('hk-filter-all').addEventListener('click', () => {
    state.housekeepingFilter = 'all';
    renderHousekeepingView(user);
  });

  if (!canUpdate) return;

  const actionError = document.querySelector('[data-testid="hk-action-error"]');
  document.querySelectorAll('[data-hk-action]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      actionError.hidden = true;
      const unitId = btn.dataset.unit;

      if (state.previewMode) {
        const unit = state.seedUnits.find((u) => u._id === unitId);
        if (!unit) return;
        if (btn.dataset.hkAction === 'start') {
          unit.cleanliness = 'cleaning';
        } else if (btn.dataset.hkAction === 'finish') {
          unit.cleanliness = unit.occupancy === 'occupied' ? 'dirty' : 'clean';
        }
        await renderHousekeepingView(user);
        return;
      }

      try {
        if (btn.dataset.hkAction === 'start') {
          await startHousekeepingRoom(unitId);
        } else {
          await finishHousekeepingRoom(unitId);
        }
        await renderHousekeepingView(user);
      } catch (err) {
        actionError.textContent = err.message;
        actionError.hidden = false;
      }
    });
  });
}

async function renderStaffView() {
  let staffList = state.seedStaff;
  let payouts = [];
  let loadError = '';

  if (!state.previewMode) {
    try {
      const [staffData, payrollData] = await Promise.all([
        fetchAdminStaff(),
        fetchPayrollHistory(),
      ]);
      staffList = Array.isArray(staffData) ? staffData : staffData?.staff || [];
      payouts = Array.isArray(payrollData)
        ? payrollData
        : payrollData?.payouts || [];
    } catch (err) {
      staffList = [];
      loadError = err.message;
    }
  }

  appRoot.innerHTML = `
    <section class="card" data-testid="staff-view">
      <div class="row-between">
        <div>
          <h1>Staff &amp; Payroll Oversight</h1>
          <p class="muted">
            Default base rates: Booking Staff $120 MXN/hr &middot; Cleaning Staff $90 MXN/hr.
            Payroll records loaded: <strong data-testid="payroll-count">${payouts.length}</strong>.
          </p>
        </div>
        <button type="button" class="btn btn-primary btn-sm" data-testid="run-payroll-btn">
          Run Payroll
        </button>
      </div>

      ${loadError ? `<div class="alert alert-error" data-testid="staff-load-error">${escapeHtml(loadError)}</div>` : ''}
      <div data-testid="payroll-error" class="alert alert-error" hidden></div>
      <div data-testid="payroll-success" class="alert alert-success" hidden></div>

      <div class="table-wrap">
        <table data-testid="staff-table">
          <thead>
            <tr>
              <th>Employee</th>
              <th>Role</th>
              <th>Hourly Rate</th>
              <th>Hours Worked</th>
              <th>Output Metric</th>
              <th>Est. Payout</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            ${
              staffList.length === 0
                ? '<tr><td colspan="7" class="muted">No staff accounts loaded.</td></tr>'
                : staffList
                    .map((member) => {
                      const rate =
                        member.hourly_rate ??
                        (typeof member.hourly_rate_cents === 'number'
                          ? member.hourly_rate_cents / 100
                          : 0);
                      const hours = member.hours_worked ?? 0;
                      const displayName =
                        member.name || getDisplayName(member) || member.email;
                      const metricText = member.metric_label
                        ? `${member.metric_label}: ${member.metric_value ?? 0}`
                        : `Tasks: ${member.tasks_completed ?? member.metric_value ?? 0}`;
                      return `
              <tr>
                <td>
                  <strong>${escapeHtml(displayName)}</strong><br />
                  <span class="muted">${escapeHtml(member.email)}</span>
                </td>
                <td>${escapeHtml(getRoleLabel(member.role))}</td>
                <td>$${escapeHtml(rate)} MXN/hr</td>
                <td>${escapeHtml(hours)} hrs</td>
                <td>${escapeHtml(metricText)}</td>
                <td><strong>$${escapeHtml(rate * hours)} MXN</strong></td>
                <td><span class="badge badge-clean">${escapeHtml(member.status || 'active')}</span></td>
              </tr>
            `;
                    })
                    .join('')
            }
          </tbody>
        </table>
      </div>
    </section>
  `;

  const payrollBtn = document.querySelector('[data-testid="run-payroll-btn"]');
  const payrollError = document.querySelector('[data-testid="payroll-error"]');
  const payrollSuccess = document.querySelector(
    '[data-testid="payroll-success"]'
  );

  payrollBtn.addEventListener('click', async () => {
    payrollError.hidden = true;
    payrollSuccess.hidden = true;

    if (state.previewMode) {
      payrollSuccess.textContent = 'Preview mode: simulated payroll completed.';
      payrollSuccess.hidden = false;
      return;
    }

    try {
      const res = await runPayroll();
      const totalPesos =
        typeof res?.total_cents === 'number' ? res.total_cents / 100 : 0;
      await renderStaffView();
      const updatedSuccess = document.querySelector(
        '[data-testid="payroll-success"]'
      );
      updatedSuccess.textContent = `Payroll executed successfully ($${totalPesos} MXN total).`;
      updatedSuccess.hidden = false;
    } catch (err) {
      payrollError.textContent = err.message;
      payrollError.hidden = false;
    }
  });
}

async function router() {
  const route = getRoute();
  const user = getStoredUser();

  syncHeader(route);

  if (!user || route === 'login') {
    renderLoginView();
    return;
  }

  if (!isEmployeeRole(user.role)) {
    renderAccessDeniedView(
      route === 'dashboard' ? 'Employee Portal' : route,
      user
    );
    return;
  }

  const targetSection =
    route === 'dashboard' ? getDefaultSectionForUser(user) : route;

  const allowedRoles = SECTION_ROLES[targetSection];
  if (!allowedRoles) {
    navigate(`#${getDefaultSectionForUser(user)}`);
    return;
  }

  if (!hasRole(user, allowedRoles)) {
    renderAccessDeniedView(targetSection, user);
    return;
  }

  syncHeader(targetSection);

  if (targetSection === 'room-management') {
    await renderRoomManagementView();
  } else if (targetSection === 'check-in') {
    await renderCheckInView();
  } else if (targetSection === 'housekeeping') {
    await renderHousekeepingView(user);
  } else if (targetSection === 'staff') {
    await renderStaffView();
  }
}

previewBtn.addEventListener('click', () => {
  state.previewMode = !state.previewMode;
  router();
});

logoutBtn.addEventListener('click', async () => {
  try {
    if (!state.previewMode) {
      await logout();
    }
  } catch {
    // Clear local session even if backend token already expired
  } finally {
    clearSession();
    navigate('#login');
  }
});

window.addEventListener('hashchange', router);

initHealthCheck();
router();

import {
  ApiError,
  cancelReservation,
  checkHealth,
  confirmPasswordReset,
  createPaymentCard,
  createReservation,
  fetchPaymentCards,
  fetchMyReservations,
  fetchRoomDetail,
  fetchRooms,
  login,
  logout,
  registerClient,
  requestPasswordReset,
} from '../shared/api.js';
import {
  clearSession,
  getPortalUrlForRole,
  getStoredUser,
  isEmployeeRole,
  saveSession,
} from '../shared/auth.js';
import {
  addDaysIso,
  diffDays,
  escapeHtml,
  formatAmenities,
  formatMxnFromRoom,
  getDisplayName,
  getRoomPricePesos,
  getRoomTypeLabel,
  getTodayIsoDate,
  validateEmail,
  validatePassword,
  validatePriceRange,
  validateSearchCriteria,
} from '../shared/utils.js';

const SEED_ROOMS = [
  {
    _id: 'R-001',
    name: 'Standard Double',
    room_type: 'double',
    description: 'A comfortable room with one queen bed for up to two guests.',
    price_cents: 100000,
    amenities: ['wifi'],
    photos: [
      { url: '/images/rooms/r-001-1.jpg', alt: 'Standard Double, photo 1' },
    ],
    max_guests: 2,
    bed_configuration: '1 Queen Bed',
  },
  {
    _id: 'R-002',
    name: 'Deluxe Double',
    room_type: 'double',
    description: 'A spacious room with two double beds and a private balcony.',
    price_cents: 150000,
    amenities: ['wifi', 'balcony'],
    photos: [
      { url: '/images/rooms/r-002-1.jpg', alt: 'Deluxe Double, photo 1' },
      { url: '/images/rooms/r-002-2.jpg', alt: 'Deluxe Double, photo 2' },
      { url: '/images/rooms/r-002-3.jpg', alt: 'Deluxe Double, photo 3' },
    ],
    max_guests: 4,
    bed_configuration: '2 Double Beds',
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
  },
];

const state = {
  previewMode: false,
  rooms: [],
  search: {
    checkIn: getTodayIsoDate(),
    checkOut: addDaysIso(getTodayIsoDate(), 1),
    guests: 2,
    rooms: 1,
    minPrice: '',
    maxPrice: '',
    roomType: '',
    amenities: [],
    sort: '',
  },
};

const appRoot = document.getElementById('app-root');
const statusPill = document.querySelector('[data-testid="backend-status"]');
const previewBtn = document.querySelector(
  '[data-testid="toggle-preview-mode"]'
);
const navAccount = document.querySelector('[data-testid="nav-account"]');
const navLogin = document.querySelector('[data-testid="nav-login"]');
const navRegister = document.querySelector('[data-testid="nav-register"]');
const userGreeting = document.querySelector(
  '[data-testid="user-display-name"]'
);
const logoutBtn = document.querySelector('[data-testid="logout-btn"]');

function syncHeader() {
  const user = getStoredUser();
  const loggedIn = Boolean(user);

  navAccount.hidden = !loggedIn;
  navLogin.hidden = loggedIn;
  navRegister.hidden = loggedIn;
  userGreeting.hidden = !loggedIn;
  logoutBtn.hidden = !loggedIn;

  if (loggedIn) {
    userGreeting.textContent = getDisplayName(user);
  }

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

function getRoute() {
  const hash = window.location.hash.replace(/^#/, '') || 'rooms';
  const [pathPart, queryPart] = hash.split('?');
  const params = new URLSearchParams(queryPart || '');
  return { path: pathPart, params };
}

function navigate(hash) {
  window.location.hash = hash;
}

function filterAndSortLocalRooms(list) {
  let result = [...list];
  const { minPrice, maxPrice, roomType, amenities, sort } = state.search;

  if (roomType) {
    result = result.filter((r) => r.room_type === roomType);
  }
  if (minPrice !== '') {
    result = result.filter((r) => getRoomPricePesos(r) >= Number(minPrice));
  }
  if (maxPrice !== '') {
    result = result.filter((r) => getRoomPricePesos(r) <= Number(maxPrice));
  }
  if (amenities.length > 0) {
    result = result.filter((r) =>
      amenities.every((a) => (r.amenities || []).includes(a))
    );
  }
  if (sort === 'price_asc') {
    result.sort((a, b) => getRoomPricePesos(a) - getRoomPricePesos(b));
  } else if (sort === 'price_desc') {
    result.sort((a, b) => getRoomPricePesos(b) - getRoomPricePesos(a));
  }
  return result;
}

async function loadRooms() {
  if (state.previewMode) {
    return filterAndSortLocalRooms(SEED_ROOMS);
  }

  const query = {
    check_in: state.search.checkIn,
    check_out: state.search.checkOut,
    guests: state.search.guests,
    rooms: state.search.rooms,
    min_price: state.search.minPrice,
    max_price: state.search.maxPrice,
    room_type: state.search.roomType,
    amenities: state.search.amenities,
    sort: state.search.sort,
  };
  const data = await fetchRooms(query);
  return Array.isArray(data) ? data : data.rooms || data.items || [];
}

function renderRoomCards(rooms) {
  const container = document.querySelector('[data-testid="rooms-list"]');
  if (!container) return;

  if (!rooms.length) {
    container.innerHTML =
      '<div class="card" data-testid="empty-rooms">No rooms match your criteria.</div>';
    return;
  }

  container.innerHTML = rooms
    .map((room) => {
      const id = escapeHtml(room._id || room.id);
      const photo = room.photos?.[0] || { url: '', alt: room.name };
      return `
        <article class="room-card" data-testid="room-card-${id}">
          <img
            src="${escapeHtml(photo.url)}"
            alt="${escapeHtml(photo.alt || room.name)}"
          />
          <div class="room-card-body">
            <h3>${escapeHtml(room.name)}</h3>
            <div class="room-meta">
              ${escapeHtml(getRoomTypeLabel(room.room_type))}
              &middot; Max ${escapeHtml(room.max_guests || 1)} guest(s)
            </div>
            <div class="room-meta" data-testid="room-amenities-${id}">
              ${escapeHtml(formatAmenities(room.amenities))}
            </div>
            <p>${escapeHtml(room.description || '')}</p>
            <div class="row-between">
              <span class="room-price" data-testid="room-price-${id}">
                ${escapeHtml(formatMxnFromRoom(room))} / night
              </span>
              <a
                href="#room/${encodeURIComponent(room._id || room.id)}"
                class="btn btn-primary btn-sm"
                data-testid="view-room-${id}"
              >
                View Details
              </a>
            </div>
          </div>
        </article>
      `;
    })
    .join('');
}

async function renderRoomsView() {
  const s = state.search;
  appRoot.innerHTML = `
    <section class="card">
      <h1>Find Your Room</h1>
      <div data-testid="search-error" class="alert alert-error" hidden></div>

      <form id="search-form" class="stack" novalidate data-testid="search-form">
        <div class="form-grid">
          <div class="field">
            <label for="check-in">Check-in</label>
            <input id="check-in" name="checkIn" type="date" value="${escapeHtml(s.checkIn)}" data-testid="input-check-in" />
          </div>
          <div class="field">
            <label for="check-out">Check-out</label>
            <input id="check-out" name="checkOut" type="date" value="${escapeHtml(s.checkOut)}" data-testid="input-check-out" />
          </div>
          <div class="field">
            <label for="guests">Guests (1–10)</label>
            <input id="guests" name="guests" type="number" min="1" max="10" value="${escapeHtml(s.guests)}" data-testid="input-guests" />
          </div>
          <div class="field">
            <label for="rooms">Rooms (1–5)</label>
            <input id="rooms" name="rooms" type="number" min="1" max="5" value="${escapeHtml(s.rooms)}" data-testid="input-rooms" />
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label for="min-price">Min Price (MXN)</label>
            <input id="min-price" name="minPrice" type="number" min="0" value="${escapeHtml(s.minPrice)}" data-testid="input-min-price" />
          </div>
          <div class="field">
            <label for="max-price">Max Price (MXN)</label>
            <input id="max-price" name="maxPrice" type="number" min="0" value="${escapeHtml(s.maxPrice)}" data-testid="input-max-price" />
          </div>
          <div class="field">
            <label for="room-type">Room Type</label>
            <select id="room-type" name="roomType" data-testid="select-room-type">
              <option value="">All types</option>
              <option value="single" ${s.roomType === 'single' ? 'selected' : ''}>Single</option>
              <option value="double" ${s.roomType === 'double' ? 'selected' : ''}>Double</option>
              <option value="suite" ${s.roomType === 'suite' ? 'selected' : ''}>Suite</option>
            </select>
          </div>
          <div class="field">
            <label for="sort-by">Sort by Price</label>
            <select id="sort-by" name="sort" data-testid="select-sort">
              <option value="">Default</option>
              <option value="price_asc" ${s.sort === 'price_asc' ? 'selected' : ''}>Lowest to Highest</option>
              <option value="price_desc" ${s.sort === 'price_desc' ? 'selected' : ''}>Highest to Lowest</option>
            </select>
          </div>
        </div>

        <div class="row-between">
          <div class="checkbox-group" data-testid="amenities-filter">
            <label><input type="checkbox" name="amenities" value="wifi" ${s.amenities.includes('wifi') ? 'checked' : ''} data-testid="amenity-wifi" /> Wi-Fi</label>
            <label><input type="checkbox" name="amenities" value="balcony" ${s.amenities.includes('balcony') ? 'checked' : ''} data-testid="amenity-balcony" /> Balcony</label>
            <label><input type="checkbox" name="amenities" value="minibar" ${s.amenities.includes('minibar') ? 'checked' : ''} data-testid="amenity-minibar" /> Minibar</label>
          </div>
          <button type="submit" class="btn btn-primary" data-testid="search-submit">
            Search Rooms
          </button>
        </div>
      </form>
    </section>

    <section class="rooms-grid" data-testid="rooms-list">
      <div class="card">Loading rooms...</div>
    </section>
  `;

  const errorBox = document.querySelector('[data-testid="search-error"]');
  const form = document.getElementById('search-form');

  const executeSearch = async () => {
    errorBox.hidden = true;
    const criteriaErrors = validateSearchCriteria(state.search);
    const priceError = validatePriceRange(
      state.search.minPrice,
      state.search.maxPrice
    );
    if (priceError) criteriaErrors.push(priceError);

    if (criteriaErrors.length > 0) {
      errorBox.textContent = criteriaErrors.join(' ');
      errorBox.hidden = false;
      return;
    }

    try {
      state.rooms = await loadRooms();
      renderRoomCards(state.rooms);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : 'Check your internet connection';
      errorBox.innerHTML = `
        <div class="row-between">
          <span>${escapeHtml(message)}</span>
          <button type="button" class="btn btn-secondary btn-sm" data-testid="retry-rooms-btn">
            Retry
          </button>
        </div>
      `;
      errorBox.hidden = false;
      errorBox
        .querySelector('[data-testid="retry-rooms-btn"]')
        .addEventListener('click', executeSearch);
      renderRoomCards([]);
    }
  };

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const fd = new FormData(form);
    state.search = {
      checkIn: fd.get('checkIn') || '',
      checkOut: fd.get('checkOut') || '',
      guests: Number(fd.get('guests')),
      rooms: Number(fd.get('rooms')),
      minPrice: fd.get('minPrice') || '',
      maxPrice: fd.get('maxPrice') || '',
      roomType: fd.get('roomType') || '',
      amenities: fd.getAll('amenities'),
      sort: fd.get('sort') || '',
    };
    executeSearch();
  });

  await executeSearch();
}

async function renderRoomDetailView(roomId) {
  appRoot.innerHTML = '<div class="card">Loading room details...</div>';

  let room = null;
  try {
    if (state.previewMode) {
      room = SEED_ROOMS.find((r) => r._id === roomId) || null;
      if (!room) throw new Error('Room not found');
    } else {
      const data = await fetchRoomDetail(roomId);
      room = data?.room || data;
    }
  } catch {
    appRoot.innerHTML = `
      <section class="card" data-testid="room-not-found">
        <h1>Room not found</h1>
        <p>The requested room category (${escapeHtml(roomId)}) does not exist.</p>
        <a href="#rooms" class="btn btn-secondary">Back to Rooms</a>
      </section>
    `;
    return;
  }

  const user = getStoredUser();
  const photos = Array.isArray(room.photos) ? room.photos : [];
  const pricePerNight = getRoomPricePesos(room);
  const currentYear = Number(getTodayIsoDate().slice(0, 4));
  const nights = Math.max(
    1,
    diffDays(state.search.checkIn, state.search.checkOut) || 1
  );

  appRoot.innerHTML = `
    <section class="card" data-testid="room-detail">
      <div class="row-between">
        <div>
          <a href="#rooms" class="muted-link">&larr; Back to rooms</a>
          <h1 data-testid="room-detail-name">${escapeHtml(room.name)}</h1>
          <div class="room-meta">
            ${escapeHtml(getRoomTypeLabel(room.room_type))}
            &middot; ${escapeHtml(room.bed_configuration || 'Standard bedding')}
            &middot; Max ${escapeHtml(room.max_guests || 1)} guest(s) per room
          </div>
        </div>
        <div class="room-price" data-testid="room-detail-price">
          ${escapeHtml(formatMxnFromRoom(room))} per night
        </div>
      </div>

      <div class="gallery-grid" data-testid="room-photos">
        ${photos
          .map(
            (photo, idx) => `
          <img
            src="${escapeHtml(photo.url)}"
            alt="${escapeHtml(photo.alt || `${room.name}, photo ${idx + 1}`)}"
            data-testid="room-photo-${idx}"
          />
        `
          )
          .join('')}
      </div>

      <p data-testid="room-detail-description">${escapeHtml(room.description || '')}</p>
      <p>
        <strong>Amenities:</strong>
        <span data-testid="room-detail-amenities">${escapeHtml(formatAmenities(room.amenities))}</span>
      </p>
    </section>

    <section class="card" data-testid="booking-section">
      <h2>Reserve This Room Category</h2>
      ${
        !user
          ? `<p>Please <a href="#login" data-testid="booking-login-link">log in</a> as a client to book this room category.</p>`
          : `
        <div data-testid="booking-error" class="alert alert-error" hidden></div>
        <div data-testid="booking-success" class="alert alert-success" hidden></div>
        <form id="booking-form" class="stack" novalidate data-testid="booking-form">
          <div class="form-grid">
            <div class="field">
              <label for="book-checkin">Check-in</label>
              <input id="book-checkin" name="checkIn" type="date" value="${escapeHtml(state.search.checkIn)}" data-testid="booking-check-in" />
            </div>
            <div class="field">
              <label for="book-checkout">Check-out</label>
              <input id="book-checkout" name="checkOut" type="date" value="${escapeHtml(state.search.checkOut)}" data-testid="booking-check-out" />
            </div>
            <div class="field">
              <label for="book-rooms">Rooms (1–5)</label>
              <input id="book-rooms" name="rooms" type="number" min="1" max="5" value="${escapeHtml(state.search.rooms)}" data-testid="booking-rooms" />
            </div>
            <div class="field">
              <label for="book-guests">Guests (1–10)</label>
              <input id="book-guests" name="guests" type="number" min="1" max="10" value="${escapeHtml(state.search.guests)}" data-testid="booking-guests" />
            </div>
          </div>

          ${
            state.previewMode
              ? ''
              : `
          <div class="field">
            <label for="booking-card">Payment card</label>
            <select id="booking-card" name="cardId" data-testid="booking-card">
              <option value="new">Add a payment card</option>
            </select>
            <small data-testid="booking-card-status" class="room-meta" aria-live="polite"></small>
          </div>
          <div class="form-grid" data-testid="booking-new-card">
            <div class="field">
              <label for="booking-card-holder">Cardholder name</label>
              <input id="booking-card-holder" name="holder_name" autocomplete="cc-name" maxlength="100" data-testid="booking-card-holder" />
            </div>
            <div class="field">
              <label for="booking-card-number">Card number</label>
              <input id="booking-card-number" name="card_number" autocomplete="cc-number" inputmode="numeric" data-testid="booking-card-number" />
            </div>
            <div class="field">
              <label for="booking-card-cvv">Security code</label>
              <input id="booking-card-cvv" name="cvv" autocomplete="cc-csc" inputmode="numeric" data-testid="booking-card-cvv" />
            </div>
            <div class="field">
              <label for="booking-card-month">Expiry month</label>
              <input id="booking-card-month" name="exp_month" type="number" min="1" max="12" value="12" />
            </div>
            <div class="field">
              <label for="booking-card-year">Expiry year</label>
              <input
                id="booking-card-year"
                name="exp_year"
                type="number"
                min="${currentYear}"
                max="2100"
                value="${currentYear + 1}"
              />
            </div>
          </div>
          `
          }

          <p class="room-meta" data-testid="booking-total">
            Estimated total: $${pricePerNight * nights * state.search.rooms} MXN
            (${nights} night(s) &times; ${state.search.rooms} room(s))
          </p>

          <button type="submit" class="btn btn-primary" data-testid="booking-submit">
            Confirm Virtual Room Reservation
          </button>
        </form>
      `
      }
    </section>
  `;

  const bookingForm = document.getElementById('booking-form');
  if (!bookingForm) return;

  const bookingError = document.querySelector('[data-testid="booking-error"]');
  const bookingSuccess = document.querySelector(
    '[data-testid="booking-success"]'
  );
  const totalEl = document.querySelector('[data-testid="booking-total"]');
  const cardSelect = document.querySelector('[data-testid="booking-card"]');
  const newCardFields = document.querySelector('[data-testid="booking-new-card"]');
  const cardStatus = document.querySelector('[data-testid="booking-card-status"]');

  const updateTotal = () => {
    const fd = new FormData(bookingForm);
    const n = Math.max(1, diffDays(fd.get('checkIn'), fd.get('checkOut')) || 1);
    const r = Math.max(1, Number(fd.get('rooms')) || 1);
    totalEl.textContent = `Estimated total: $${pricePerNight * n * r} MXN (${n} night(s) x ${r} room(s))`;
  };

  bookingForm.addEventListener('input', updateTotal);
  if (cardSelect) {
    cardSelect.addEventListener('change', () => {
      newCardFields.hidden = cardSelect.value !== 'new';
    });

    fetchPaymentCards()
      .then((data) => {
        const cards = Array.isArray(data?.cards) ? data.cards : [];
        for (const card of cards) {
          const option = document.createElement('option');
          option.value = card.id;
          option.textContent = `${String(card.brand).toUpperCase()} •••• ${card.last4} (exp. ${card.exp_month}/${card.exp_year})`;
          cardSelect.append(option);
        }
        if (cards.length > 0) cardSelect.value = cards[0].id;
        newCardFields.hidden = cardSelect.value !== 'new';
      })
      .catch((err) => {
        cardStatus.textContent = `Could not load saved cards: ${err.message}. You can add a new card below.`;
      });
  }

  bookingForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    bookingError.hidden = true;
    bookingSuccess.hidden = true;

    const fd = new FormData(bookingForm);
    const roomCount = Number(fd.get('rooms'));
    const roomTypeId = room._id || room.id;
    const payload = {
      check_in: fd.get('checkIn'),
      check_out: fd.get('checkOut'),
      rooms: [{ room_type_id: roomTypeId, quantity: roomCount }],
      guests: Number(fd.get('guests')),
    };

    const errors = validateSearchCriteria({
      checkIn: payload.check_in,
      checkOut: payload.check_out,
      guests: payload.guests,
      rooms: roomCount,
    });

    const maxPerRoom = Number(room.max_guests || 4);
    if (payload.guests > roomCount * maxPerRoom) {
      errors.push(
        `Selected room type allows up to ${maxPerRoom} guest(s) per room.`
      );
    }

    if (errors.length > 0) {
      bookingError.textContent = errors.join(' ');
      bookingError.hidden = false;
      return;
    }

    if (state.previewMode) {
      bookingSuccess.textContent =
        'Preview mode: reservation passed client validation (connect backend for real persistence).';
      bookingSuccess.hidden = false;
      return;
    }

    try {
      if (cardSelect) {
        if (cardSelect.value === 'new') {
          const cardData = await createPaymentCard({
            holder_name: fd.get('holder_name'),
            card_number: fd.get('card_number'),
            cvv: fd.get('cvv'),
            exp_month: Number(fd.get('exp_month')),
            exp_year: Number(fd.get('exp_year')),
          });
          const savedCard = cardData.card;
          payload.card_id = savedCard.id;
          const option = document.createElement('option');
          option.value = savedCard.id;
          option.textContent = `${String(savedCard.brand).toUpperCase()} •••• ${savedCard.last4} (exp. ${savedCard.exp_month}/${savedCard.exp_year})`;
          cardSelect.append(option);
          cardSelect.value = savedCard.id;
          newCardFields.hidden = true;
          bookingForm.elements['card_number'].value = '';
          bookingForm.elements['cvv'].value = '';
        } else {
          payload.card_id = cardSelect.value;
        }
      }
      await createReservation(payload);
      bookingSuccess.textContent = 'Reservation created successfully.';
      bookingSuccess.hidden = false;
    } catch (err) {
      bookingError.textContent = err.message;
      bookingError.hidden = false;
    }
  });
}

function renderLoginView() {
  appRoot.innerHTML = `
    <section class="card auth-card" data-testid="login-view">
      <h1>Client Log In</h1>
      <div data-testid="login-error" class="alert alert-error" hidden></div>

      <form id="login-form" class="stack" novalidate data-testid="login-form">
        <div class="field">
          <label for="login-email">Email</label>
          <input id="login-email" name="email" type="email" autocomplete="email" data-testid="login-email" />
        </div>
        <div class="field">
          <label for="login-password">Password</label>
          <input id="login-password" name="password" type="password" autocomplete="current-password" data-testid="login-password" />
        </div>
        <button type="submit" class="btn btn-primary" data-testid="login-submit">
          Log In
        </button>
      </form>

      <p class="room-meta">
        <a href="#reset-password" data-testid="forgot-password-link">Forgot password?</a>
        &middot;
        <a href="#register" data-testid="go-register-link">Create an account</a>
      </p>
    </section>
  `;

  const form = document.getElementById('login-form');
  const errorBox = document.querySelector('[data-testid="login-error"]');

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    errorBox.hidden = true;

    const fd = new FormData(form);
    const email = String(fd.get('email') || '').trim();
    const password = String(fd.get('password') || '');

    if (!email || !password) {
      errorBox.textContent = 'Invalid email or password';
      errorBox.hidden = false;
      return;
    }

    if (state.previewMode) {
      if (
        email.toLowerCase() === 'client1@example.com' &&
        password === 'Client1Pass'
      ) {
        saveSession({
          token: 'preview-token-u01',
          user: {
            _id: '000000000000000000000001',
            email: 'client1@example.com',
            role: 'user',
            first_name: 'Client',
            last_name: 'One',
          },
        });
        syncHeader();
        navigate('#rooms');
        return;
      }
      errorBox.textContent = 'Invalid email or password';
      errorBox.hidden = false;
      return;
    }

    try {
      const res = await login(email, password);
      const user = res.user || res;
      const token = res.token || res.access_token || 'session-cookie';
      saveSession({ token, user });
      syncHeader();

      if (isEmployeeRole(user.role)) {
        window.location.href = getPortalUrlForRole(user.role);
        return;
      }
      navigate('#rooms');
    } catch (err) {
      errorBox.textContent =
        err.status === 401 ? 'Invalid email or password' : err.message;
      errorBox.hidden = false;
    }
  });
}

function renderRegisterView() {
  appRoot.innerHTML = `
    <section class="card auth-card" data-testid="register-view">
      <h1>Create Client Account</h1>
      <div data-testid="register-error" class="alert alert-error" hidden></div>
      <div data-testid="register-success" class="alert alert-success" hidden></div>

      <form id="register-form" class="stack" novalidate data-testid="register-form">
        <div class="field">
          <label for="reg-first-name">First Name</label>
          <input id="reg-first-name" name="first_name" type="text" data-testid="register-first-name" />
        </div>
        <div class="field">
          <label for="reg-last-name">Last Name</label>
          <input id="reg-last-name" name="last_name" type="text" data-testid="register-last-name" />
        </div>
        <div class="field">
          <label for="reg-email">Email</label>
          <input id="reg-email" name="email" type="email" autocomplete="email" data-testid="register-email" />
        </div>
        <div class="field">
          <label for="reg-password">Password (8–64 chars, letters &amp; numbers)</label>
          <input id="reg-password" name="password" type="password" autocomplete="new-password" data-testid="register-password" />
        </div>
        <button type="submit" class="btn btn-primary" data-testid="register-submit">
          Register
        </button>
      </form>
    </section>
  `;

  const form = document.getElementById('register-form');
  const errorBox = document.querySelector('[data-testid="register-error"]');
  const successBox = document.querySelector('[data-testid="register-success"]');

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    errorBox.hidden = true;
    successBox.hidden = true;

    const fd = new FormData(form);
    const email = String(fd.get('email') || '').trim();
    const password = String(fd.get('password') || '');
    const firstName = String(fd.get('first_name') || '').trim();
    const lastName = String(fd.get('last_name') || '').trim();

    const emailErr = validateEmail(email);
    if (emailErr) {
      errorBox.textContent = emailErr;
      errorBox.hidden = false;
      return;
    }

    const passErr = validatePassword(password);
    if (passErr) {
      errorBox.textContent = passErr;
      errorBox.hidden = false;
      return;
    }

    const payload = { email, password };
    if (firstName) payload.first_name = firstName;
    if (lastName) payload.last_name = lastName;

    if (state.previewMode) {
      if (email.toLowerCase() === 'client1@example.com') {
        errorBox.textContent = 'email already registered';
        errorBox.hidden = false;
        return;
      }
      successBox.textContent =
        'Account created (preview mode). You can now log in.';
      successBox.hidden = false;
      return;
    }

    try {
      await registerClient(payload);
      successBox.textContent =
        'Account created successfully. You can now log in.';
      successBox.hidden = false;
      form.reset();
    } catch (err) {
      errorBox.textContent =
        err.status === 409 ? 'email already registered' : err.message;
      errorBox.hidden = false;
    }
  });
}

function renderResetPasswordView(params) {
  const tokenFromUrl = params.get('token') || '';

  appRoot.innerHTML = `
    <section class="card auth-card" data-testid="reset-password-view">
      <h1>Reset Password</h1>
      <div data-testid="reset-error" class="alert alert-error" hidden></div>
      <div data-testid="reset-success" class="alert alert-success" hidden></div>

      <form id="reset-request-form" class="stack" novalidate data-testid="reset-request-form">
        <div class="field">
          <label for="reset-email">Account Email</label>
          <input id="reset-email" name="email" type="email" data-testid="reset-email" />
        </div>
        <button type="submit" class="btn btn-secondary" data-testid="reset-request-submit">
          Send Reset Link
        </button>
      </form>

      <hr />

      <form id="reset-confirm-form" class="stack" novalidate data-testid="reset-confirm-form">
        <div class="field">
          <label for="reset-token">Reset Token</label>
          <input id="reset-token" name="token" type="text" value="${escapeHtml(tokenFromUrl)}" data-testid="reset-token" />
        </div>
        <div class="field">
          <label for="reset-new-password">New Password</label>
          <input id="reset-new-password" name="password" type="password" data-testid="reset-new-password" />
        </div>
        <button type="submit" class="btn btn-primary" data-testid="reset-confirm-submit">
          Set New Password
        </button>
      </form>
    </section>
  `;

  const errorBox = document.querySelector('[data-testid="reset-error"]');
  const successBox = document.querySelector('[data-testid="reset-success"]');

  document
    .getElementById('reset-request-form')
    .addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      successBox.hidden = true;

      const email = String(
        new FormData(event.target).get('email') || ''
      ).trim();
      const emailErr = validateEmail(email);
      if (emailErr) {
        errorBox.textContent = emailErr;
        errorBox.hidden = false;
        return;
      }

      try {
        if (!state.previewMode) {
          await requestPasswordReset(email);
        }
        successBox.textContent =
          'If an account exists for that email, a reset link has been sent (valid for 10 minutes).';
        successBox.hidden = false;
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });

  document
    .getElementById('reset-confirm-form')
    .addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      successBox.hidden = true;

      const fd = new FormData(event.target);
      const token = String(fd.get('token') || '').trim();
      const newPassword = String(fd.get('password') || '');

      if (!token) {
        errorBox.textContent = 'Reset token is required.';
        errorBox.hidden = false;
        return;
      }

      const passErr = validatePassword(newPassword);
      if (passErr) {
        errorBox.textContent = passErr;
        errorBox.hidden = false;
        return;
      }

      try {
        if (!state.previewMode) {
          await confirmPasswordReset(token, newPassword);
        }
        successBox.textContent =
          'Password updated successfully. You can now log in.';
        successBox.hidden = false;
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    });
}

async function renderAccountView() {
  const user = getStoredUser();
  if (!user) {
    navigate('#login');
    return;
  }

  let reservations = [];
  let loadError = '';

  if (!state.previewMode) {
    try {
      const data = await fetchMyReservations();
      reservations = Array.isArray(data) ? data : data?.reservations || [];
    } catch (err) {
      loadError = err.message;
    }
  }

  appRoot.innerHTML = `
    <section class="card" data-testid="account-view">
      <h1>My Account</h1>
      <p><strong>Name:</strong> ${escapeHtml(getDisplayName(user))}</p>
      <p><strong>Email:</strong> ${escapeHtml(user.email)}</p>
      <p><strong>Role:</strong> ${escapeHtml(user.role)}</p>
    </section>

    <section class="card" data-testid="account-reservations">
      <h2>My Reservations</h2>
      ${
        loadError
          ? `<div class="alert alert-error" data-testid="account-reservations-error">${escapeHtml(loadError)}</div>`
          : ''
      }
      <div data-testid="account-action-error" class="alert alert-error" hidden></div>
      ${
        reservations.length === 0
          ? '<p class="room-meta" data-testid="empty-reservations">You have no reservations yet.</p>'
          : `
        <div class="stack" data-testid="reservations-list">
          ${reservations
            .map((res) => {
              const id = escapeHtml(res.id || res._id);
              const status = escapeHtml(res.status || 'reserved');
              const cancellable =
                res.status === 'reserved' || res.status === 'Virtual_Reserved';
              return `
                <article class="card" data-testid="reservation-card-${id}">
                  <div class="row-between">
                    <div>
                      <strong>Reservation ${id}</strong>
                      <div class="room-meta">
                        Room: ${escapeHtml(
                          res.room_type_id ||
                            res.virtual_rooms
                              ?.map((room) => room.room_type_id)
                              .join(', ') ||
                            ''
                        )}
                        &middot; ${escapeHtml(res.check_in || '')} to ${escapeHtml(res.check_out || '')}
                        &middot; Status: <span data-testid="reservation-status-${id}">${status}</span>
                      </div>
                    </div>
                    ${
                      cancellable
                        ? `<button type="button" class="btn btn-secondary btn-sm" data-cancel-reservation="${id}" data-testid="cancel-reservation-${id}">Cancel</button>`
                        : ''
                    }
                  </div>
                </article>
              `;
            })
            .join('')}
        </div>
      `
      }
    </section>
  `;

  const actionError = document.querySelector(
    '[data-testid="account-action-error"]'
  );
  document.querySelectorAll('[data-cancel-reservation]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      actionError.hidden = true;
      try {
        await cancelReservation(btn.dataset.cancelReservation);
        await renderAccountView();
      } catch (err) {
        actionError.textContent = err.message;
        actionError.hidden = false;
      }
    });
  });
}

async function router() {
  syncHeader();
  const { path, params } = getRoute();

  if (path === 'login') {
    renderLoginView();
  } else if (path === 'register') {
    renderRegisterView();
  } else if (path === 'reset-password') {
    renderResetPasswordView(params);
  } else if (path === 'account') {
    await renderAccountView();
  } else if (path.startsWith('room/')) {
    const roomId = decodeURIComponent(path.slice('room/'.length));
    await renderRoomDetailView(roomId);
  } else {
    await renderRoomsView();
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
    // Clear local session even if backend token was already expired
  } finally {
    clearSession();
    syncHeader();
    navigate('#login');
  }
});

window.addEventListener('hashchange', router);

initHealthCheck();
router();

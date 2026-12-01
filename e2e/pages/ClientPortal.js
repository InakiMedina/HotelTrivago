import { BasePage } from './BasePage.js';

export class ClientPortal extends BasePage {
  async submitLogin(email, password) {
    await this.byTestId('login-email').fill(email);
    await this.byTestId('login-password').fill(password);
    await this.byTestId('login-submit').click();
  }

  async login(email, password) {
    await this.open('/client/#login');
    await this.submitLogin(email, password);
  }

  async register(email, password) {
    await this.byTestId('register-email').fill(email);
    await this.byTestId('register-password').fill(password);
    await this.byTestId('register-submit').click();
  }

  async logout() {
    await this.byTestId('logout-btn').click();
  }

  async openRoom(roomId) {
    await this.open(`/client/#room/${encodeURIComponent(roomId)}`);
  }
}

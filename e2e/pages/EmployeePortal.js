import { BasePage } from './BasePage.js';

// Section names used in the features → hash routes of the employee portal.
export const SECTIONS = {
  'room management': 'room-management',
  'check-in': 'check-in',
  housekeeping: 'housekeeping',
  'staff and payroll': 'staff',
};

export class EmployeePortal extends BasePage {
  async login(email, password) {
    await this.open('/employee/#login');
    await this.byTestId('employee-login-email').fill(email);
    await this.byTestId('employee-login-password').fill(password);
    await this.byTestId('employee-login-submit').click();
  }

  async openSection(name) {
    await this.open(`/employee/#${SECTIONS[name]}`);
  }

  sectionView(name) {
    return this.byTestId(`${SECTIONS[name]}-view`);
  }
}

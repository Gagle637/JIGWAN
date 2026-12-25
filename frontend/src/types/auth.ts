export interface RegisterRequest {
  email: string;
  password: string;
  privacy_consent: boolean;
}

export interface RegisterResponse {
  id: number;
  email: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
}

export interface RefreshResponse {
  access: string;
  refresh: string;
}

export interface MeResponse {
  id: number;
  email: string;
}

export interface PasswordResetRequestBody {
  email: string;
}

export interface PasswordResetConfirmBody {
  uid: string;
  token: string;
  new_password: string;
}

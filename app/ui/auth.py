import sqlite3

import streamlit as st

from app.shopping.authentication import (
    authenticate_account,
    register_account,
    request_password_reset_otp,
    verify_otp_and_reset_password,
)
from app.shopping.email_delivery import EmailDeliveryError
from app.shopping.identity import clear_chat_session, enter_guest_session
from app.ui.styles import render_login_styles
from app.ui.error_messages import safe_error_message


def render_login_screen() -> None:
    render_login_styles()
    with st.container(border=True, key="login-card"):
        st.markdown(
            """
            <div class="login-brand" aria-label="Shopwise, Your AI Shopping Assistant">
                <div class="login-wordmark">
                    <svg viewBox="0 0 48 48" aria-hidden="true">
                        <path d="M5 8h5l4.2 21.1a4 4 0 0 0 3.9 3.2h19.2a4 4 0 0 0 3.8-2.8L45 15H15.2l-.8-4H5z"/>
                        <circle cx="20" cy="39" r="3.5"/>
                        <circle cx="36" cy="39" r="3.5"/>
                    </svg>
                    <span class="brand-shop">Shop</span><span class="brand-wise">wise</span>
                </div>
                <p>Your AI Shopping Assistant</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        notice = st.session_state.pop("auth_notice", None)
        if notice:
            st.success(notice)

        st.session_state.pop("registration_recovery_code", None)
        st.session_state.pop("reset_recovery_code", None)
        auth_view = st.session_state.get("auth_view", "login")
        if auth_view in {"registration_complete", "recovery_complete"}:
            st.session_state.auth_view = "login"
            auth_view = "login"

        if auth_view == "register":
            st.subheader("Create your account")
            with st.form("registration-form", clear_on_submit=True):
                full_name = st.text_input("Full name", key="register-name")
                email = st.text_input("Email", key="register-email")
                password = st.text_input(
                    "Password (at least 8 characters)",
                    type="password",
                    key="register-password",
                )
                confirm_password = st.text_input(
                    "Confirm password",
                    type="password",
                    key="register-confirm-password",
                )
                create_account = st.form_submit_button(
                    "Create account",
                    type="primary",
                    width="stretch",
                )
            if create_account:
                if password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    try:
                        registration = register_account(email, password, full_name)
                    except ValueError as error:
                        st.error(str(error))
                    except (OSError, sqlite3.Error) as error:
                        st.error(safe_error_message(error, "Account storage is unavailable. Try again.", event="account_registration_failed"))
                    else:
                        st.session_state.auth_view = "login"
                        st.session_state.auth_notice = (
                            "Account created. You can now sign in."
                        )
                        st.rerun()
            if st.button("Back to login", width="stretch"):
                st.session_state.auth_view = "login"
                st.rerun()
            return

        if auth_view == "recovery_request":
            st.subheader("Forgot your password?")
            with st.form("password-reset-request-form", clear_on_submit=True):
                email = st.text_input("Email", key="recovery-email")
                request_code = st.form_submit_button(
                    "Send Verification Code",
                    type="primary",
                    width="stretch",
                )
            if request_code:
                try:
                    confirmation = request_password_reset_otp(email)
                except EmailDeliveryError as error:
                    st.error(str(error))
                except ValueError as error:
                    st.error(str(error))
                except (OSError, sqlite3.Error) as error:
                    st.error(safe_error_message(error, "The verification code could not be requested. Try again.", event="password_reset_request_failed"))
                else:
                    st.session_state.password_reset_email = email.strip().lower()
                    st.session_state.password_reset_notice = confirmation
                    st.session_state.auth_view = "recovery_verify"
                    st.rerun()
            if st.button("Back to login", key="recovery-request-back-to-login"):
                st.session_state.auth_view = "login"
                st.rerun()
            return

        if auth_view == "recovery_verify":
            st.subheader("Verify your email")
            email = st.session_state.get("password_reset_email", "")
            st.caption(f"Enter the 6-digit code sent to {email}.")
            request_notice = st.session_state.pop("password_reset_notice", None)
            if request_notice:
                st.info(request_notice)
            with st.form("password-reset-verify-form", clear_on_submit=True):
                otp_code = st.text_input(
                    "6-digit verification code",
                    max_chars=6,
                    key="password-reset-otp",
                )
                new_password = st.text_input(
                    "New password (at least 8 characters)",
                    type="password",
                    key="password-reset-new-password",
                )
                confirm_password = st.text_input(
                    "Confirm new password",
                    type="password",
                    key="password-reset-confirm-password",
                )
                reset_password = st.form_submit_button(
                    "Reset Password",
                    type="primary",
                    width="stretch",
                )
            if reset_password:
                if new_password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    try:
                        verify_otp_and_reset_password(
                            email,
                            otp_code,
                            new_password,
                        )
                    except ValueError as error:
                        st.error(str(error))
                    except (OSError, sqlite3.Error) as error:
                        st.error(safe_error_message(error, "Password reset could not be completed. Try again.", event="password_reset_failed"))
                    else:
                        st.session_state.pop("password_reset_email", None)
                        st.session_state.pop("password_reset_notice", None)
                        st.session_state.auth_notice = (
                            "Password reset successfully. You can now sign in with your new password."
                        )
                        st.session_state.auth_view = "login"
                        st.rerun()
            with st.container(horizontal=True):
                if st.button("Resend code", key="password-reset-resend"):
                    try:
                        confirmation = request_password_reset_otp(email)
                    except EmailDeliveryError as error:
                        st.error(str(error))
                    except ValueError as error:
                        st.error(str(error))
                    except (OSError, sqlite3.Error) as error:
                        st.error(safe_error_message(error, "The verification code could not be resent. Try again.", event="password_reset_resend_failed"))
                    else:
                        st.session_state.password_reset_notice = confirmation
                        st.rerun()
                if st.button("Back", key="password-reset-back"):
                    st.session_state.auth_view = "recovery_request"
                    st.rerun()
            return

        st.markdown(
            """
            <div class="login-intro">
                <h1>Welcome Back</h1>
                <p>Sign in to your account</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("login-form", clear_on_submit=True):
            email = st.text_input(
                "Email",
                placeholder="Enter your email address",
                key="login-email",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login-password",
            )
            login = st.form_submit_button(
                "Sign In",
                type="primary",
                width="stretch",
                key="login-submit",
            )
            with st.container(
                horizontal=True,
                key="login-actions",
                vertical_alignment="center",
            ):
                st.checkbox(
                    "Remember me",
                    disabled=True,
                    help="Persistent sign-in is not implemented. Sessions use the current browser session only.",
                    key="remember-me",
                )
                forgot_password = st.form_submit_button(
                    "Forgot Password?",
                    type="tertiary",
                    key="forgot-password",
                )
        if forgot_password:
            st.session_state.auth_view = "recovery_request"
            st.rerun()
        if login:
            try:
                account = authenticate_account(email, password)
            except (OSError, sqlite3.Error) as error:
                st.error(safe_error_message(error, "Account storage is unavailable. Try again.", event="login_storage_failed"))
            else:
                if account is None:
                    st.error("Invalid email or password.")
                else:
                    clear_chat_session(st.session_state)
                    st.session_state.access_mode = "authenticated"
                    st.session_state.authenticated_email = account["email"]
                    st.session_state.authenticated_name = account["full_name"]
                    st.session_state.authenticated_user_id = account["user_id"]
                    st.session_state.auth_view = "login"
                    st.rerun()

        st.markdown(
            '<div class="login-divider"><span>or</span></div>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Continue as Guest",
            width="stretch",
            key="continue-as-guest",
        ):
            enter_guest_session(st.session_state)
            st.rerun()
        st.markdown(
            '<p class="login-create-prompt">Don\'t have an account?</p>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Create an Account",
            width="stretch",
            key="create-account",
        ):
            st.session_state.auth_view = "register"
            st.rerun()

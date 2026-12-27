from typing import Annotated, Literal
import os
from fastapi import APIRouter, HTTPException, Query, Request, Response
from app.api.dependencies import User, auth_limits, accounts_path
from app.core import sessions
from app.schemas import models
from app.repositories import address_repository as addresses, database, order_repository as orders, products, user_data
from app.services import authentication as auth, checkout, email_codes, guest

router=APIRouter()


@router.post("/api/v1/auth/register",status_code=201)
def register(data:models.Registration,request:Request):
    auth_limits(request,data.email,"register")
    return auth.register_account(data.email,data.password,data.full_name,db_path=accounts_path(),shopping_db_path=database.DB_PATH)


@router.post("/api/v1/auth/login")
def login(data:models.Login,request:Request,response:Response):
    auth_limits(request,data.email,"login",10)
    token,account=sessions.login(data.email,data.password)
    sessions.revoke(request.cookies.get(sessions.COOKIE))
    response.set_cookie(sessions.COOKIE,token,max_age=sessions.SESSION_SECONDS,httponly=True,
                        secure=os.getenv("SHOPWISE_COOKIE_SECURE")=="true",samesite="strict",path="/")
    return account


@router.post("/api/v1/auth/logout")
def logout(request:Request,response:Response):
    sessions.revoke(request.cookies.get(sessions.COOKIE))
    response.delete_cookie(sessions.COOKIE,path="/",httponly=True,samesite="strict")
    return {"status":"signed_out"}


@router.post("/api/v1/auth/password/reset/request")
def reset_request(data:models.ResetRequest,request:Request):
    auth_limits(request,data.email,"otp-request",3)
    return {"message":auth.request_password_reset_otp(data.email,db_path=accounts_path())}


@router.post("/api/v1/auth/password/reset/confirm")
def reset_confirm(data:models.Reset,request:Request):
    auth_limits(request,data.email,"otp-confirm",5)
    auth.verify_otp_and_reset_password(data.email,data.otp_code,data.new_password,db_path=accounts_path())
    return {"status":"password_reset"}


@router.get("/api/v1/account")
def account(user:User):
    return user


@router.patch("/api/v1/account")
def edit_account(data:models.Profile,user:User):
    return auth.update_account_profile(user["email"],data.full_name,db_path=accounts_path(),shopping_db_path=database.DB_PATH)


@router.post("/api/v1/account/password")
def change_password(data:models.PasswordChange,user:User,request:Request,response:Response):
    auth_limits(request,user["email"],"password-change")
    auth.change_account_password(user["email"],data.current_password,data.new_password,db_path=accounts_path())
    sessions.revoke(request.cookies.get(sessions.COOKIE))
    response.delete_cookie(sessions.COOKIE,path="/",httponly=True,samesite="strict")
    return {"status":"password_changed"}


@router.get("/api/v1/addresses")
def list_addresses(user:User):
    return addresses.list_addresses(user["user_id"])


@router.post("/api/v1/addresses",status_code=201)
def create_address(data:models.Address,user:User):
    return addresses.create_address(user["user_id"],**data.model_dump())


@router.put("/api/v1/addresses/{address_id}")
def update_address(address_id:int,data:models.Address,user:User):
    return addresses.update_address(user["user_id"],address_id,**data.model_dump())


@router.delete("/api/v1/addresses/{address_id}",status_code=204)
def remove_address(address_id:int,user:User):
    addresses.delete_address(user["user_id"],address_id)
    return Response(status_code=204)


@router.get("/api/v1/account/email/status")
def email_status(user:User):
    return {"verified":email_codes.verified(user["email"])}


@router.post("/api/v1/account/email/verification/request")
def email_request(user:User,request:Request):
    auth_limits(request,user["email"],"verify-request",3)
    return {"message":email_codes.request_code(user["email"],"verify")}


@router.post("/api/v1/account/email/verification/confirm")
def email_confirm(user:User,data:models.VerifyEmail,request:Request):
    auth_limits(request,user["email"],"verify-confirm",5)
    email_codes.confirm(user["email"],"verify",data.otp_code)
    return {"verified":True}


@router.post("/api/v1/auth/otp/request")
def otp_request(data:models.ResetRequest,request:Request):
    auth_limits(request,data.email,"login-otp-request",3)
    return {"message":email_codes.request_code(data.email,"login")}


@router.post("/api/v1/auth/otp/confirm")
def otp_confirm(data:models.OTPConfirm,request:Request,response:Response):
    auth_limits(request,data.email,"login-otp-confirm",5)
    token,user=email_codes.confirm(data.email,"login",data.otp_code)
    sessions.revoke(request.cookies.get(sessions.COOKIE))
    response.set_cookie(sessions.COOKIE,token,max_age=sessions.SESSION_SECONDS,httponly=True,
                        secure=os.getenv("SHOPWISE_COOKIE_SECURE")=="true",samesite="strict",path="/")
    return user


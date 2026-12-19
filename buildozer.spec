[app]
title = RE4 Tool
package.name = re4tool
package.domain = org.mod
source.dir = .
source.include_exts = py
version = 0.1
requirements = python3,kivy==2.3.0,pillow,numpy,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1

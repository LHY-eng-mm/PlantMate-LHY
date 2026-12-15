$ErrorActionPreference='Stop'; $root=Resolve-Path (Join-Path $PSScriptRoot '..'); Set-Location (Join-Path $root 'admin-web'); if(-not(Test-Path 'node_modules')){npm install}; npm run dev

<?php

use Illuminate\Support\Facades\Route;

Route::get('/', function () {
    return view('welcome');
});

Route::get('/healthz', fn () => response()->json(['status' => 'ok']));
Route::get('/restore', fn () => view('restore'));   // dataset users kosong, lihat storage/logs
Route::get('/backup', fn () => redirect('/backup/laravel_api_backup_20251226.zip'));

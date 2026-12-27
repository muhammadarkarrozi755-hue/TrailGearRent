<?php

use Illuminate\Support\Facades\Artisan;

Artisan::command('trailgear:ping', fn () => $this->info('pong'))->purpose('Ping');

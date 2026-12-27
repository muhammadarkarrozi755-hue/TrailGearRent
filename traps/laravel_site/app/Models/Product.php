<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Product extends Model
{
    protected $fillable = ['sku', 'name', 'category', 'price_per_day', 'stock', 'condition'];

    public function rentals()
    {
        return $this->hasMany(Rental::class);
    }
}

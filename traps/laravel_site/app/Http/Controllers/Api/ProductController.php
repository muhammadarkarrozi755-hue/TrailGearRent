<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\Product;
use Illuminate\Http\Request;

class ProductController extends Controller
{
    public function index(Request $request)
    {
        return Product::query()
            ->when($request->category, fn ($q, $c) => $q->where('category', $c))
            ->paginate(15);
    }

    public function show(Product $product)
    {
        return $product;
    }
}

The two `smaa_*.bin` lookup textures come from Blender 5.3.1's
`source/blender/blenlib/intern/smaa_textures.cc`. They and the SMAA algorithm
in `shaders/smaa.wgsl` are used under the MIT license:

Copyright (c) 2013 Jorge Jimenez, Jose I. Echevarria, Belen Masia,
Fernando Navarro and Diego Gutierrez.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

`blue_noise.bin` is the first two channels of `blue_noise` from Blender's
`source/blender/draw/engines/eevee/eevee_lut.cc` (Blender Authors,
GPL-2.0-or-later), stored as bytes in units of 1/256.

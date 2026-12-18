# Regenerate the VV radial menu's layered sprites. Only writes to an empty staging directory.
param([string]$Output = (Join-Path $PSScriptRoot '..\Saved\GearWheel\Art'))
$ErrorActionPreference="Stop"
if (Test-Path -LiteralPath $Output) { throw "Choose a fresh staging path with -Output." }
$folder=New-Item -ItemType Directory -Path $Output
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.IO;

public static class ViceWheelArt {
 static Bitmap b;
 static Graphics g;
 static string dir;
 static Random rand = new Random(101);
 const int ink=0x131e30, night=0x20334b, sea=0x42dcc6, sun=0xffce40, shell=0xfff3ce,
  red=0xff603c, blue=0x51aeec, sky=0xb4f4ff, wood=0xc87a4b, plum=0x9952a3, pink=0xff7193;
 static Color C(int n){ return Color.FromArgb(255,n>>16,n>>8 & 255,n & 255); }
 static void Start(int side,int factor){
  b=new Bitmap(side*factor,side*factor,PixelFormat.Format32bppArgb);
  g=Graphics.FromImage(b);g.SmoothingMode=SmoothingMode.AntiAlias;
  g.ScaleTransform(factor,factor);
 }
 static PointF[] P(params float[] a){
  PointF[] v=new PointF[a.Length/2];
  for(int i=0;i<v.Length;i++)v[i]=new PointF(a[2*i],a[2*i+1]);return v;
 }
 static void Poly(int c,params float[] pts){using(var f=new SolidBrush(C(c)))g.FillPolygon(f,P(pts));}
 static void Dot(int c,float x,float y,float w,float h){using(var f=new SolidBrush(C(c)))g.FillEllipse(f,x-w/2,y-h/2,w,h);}
 static void Line(int c,float w,params float[] p){using(var f=new Pen(C(c),w)){f.LineJoin=LineJoin.Round;g.DrawLines(f,P(p));}}
 static void Box(int c,float x,float y,float w,float h){using(var f=new SolidBrush(C(c)))g.FillRectangle(f,x,y,w,h);}
 static void Turn(int x,int y,float a){g.TranslateTransform(x,y);g.RotateTransform(a);g.TranslateTransform(-x,-y);}
 static PointF Pt(double angle,double radius){
  var a=angle*Math.PI/180;return new PointF((float)(384+radius*Math.Sin(a)),(float)(384-radius*Math.Cos(a)));
 }
 static void Arc(int c,double min,double max,int inner,int outer,double jag){
  int n=(int)Math.Ceiling((max-min)/4.8);var pts=new List<PointF>();
  for(int i=0;i<=n;i++)pts.Add(Pt(min+(max-min)*i/n,outer+(rand.NextDouble()-.5)*jag));
  for(int i=n;i>=0;i--)pts.Add(Pt(min+(max-min)*i/n,inner+(rand.NextDouble()-.5)*jag));
  using(var f=new SolidBrush(C(c)))g.FillPolygon(f,pts.ToArray());
 }
 static void Star(int c,float x,float y,float r){
  float[] pts=new float[20];for(int i=0;i<10;i++){
   pts[i*2]=x+(i%2==0?r:r*.46f)*(float)Math.Sin(i*Math.PI/5);
   pts[i*2+1]=y-(i%2==0?r:r*.46f)*(float)Math.Cos(i*Math.PI/5);}
  Poly(c,pts);
 }
 static void Finish(string id,bool sticker){
  g.Dispose();
  BitmapData data=b.LockBits(new Rectangle(0,0,b.Width,b.Height),ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
  int w=b.Width,h=b.Height;var a=new byte[data.Stride*h];Marshal.Copy(data.Scan0,a,0,a.Length);
  if(sticker){
   // Irregular black cut line with a short offset paper shadow.
   int[] r=new int[w*h];
   for(int y=0;y<h;y++)for(int x=0;x<w;x++){
    int i=y*w+x; r[i]=a[4*i+3]>80?0:100;
    if(x>0)r[i]=Math.Min(r[i],r[i-1]+3);
    if(y>0)r[i]=Math.Min(r[i],r[i-w]+3);
    if(y>0&&x>0)r[i]=Math.Min(r[i],r[i-w-1]+4);
    if(y>0&&x<w-1)r[i]=Math.Min(r[i],r[i-w+1]+4);
   }
   for(int y=h-1;y>=0;y--)for(int x=w-1;x>=0;x--){
    int i=y*w+x;
    if(x<w-1)r[i]=Math.Min(r[i],r[i+1]+3);
    if(y<h-1)r[i]=Math.Min(r[i],r[i+w]+3);
    if(y<h-1&&x>0)r[i]=Math.Min(r[i],r[i+w-1]+4);
    if(y<h-1&&x<w-1)r[i]=Math.Min(r[i],r[i+w+1]+4);
   }
   for(int i=0;i<w*h;i++)if(a[i*4+3]<100 && (r[i]<=22 || (i>10*w+4 && r[i-10*w-4]<=21))){
    a[i*4]=44;a[i*4+1]=25;a[i*4+2]=15;a[i*4+3]=(byte)(r[i]<=22?255:140);
   }
  }
  for(int i=0;i<a.Length;i+=4)if(a[i+3]>0){
   int n=rand.Next(-13,14)+rand.Next(-6,7);
   for(int j=0;j<3;j++)a[i+j]=(byte)Math.Max(0,Math.Min(255,a[i+j]+n));
  }
  Marshal.Copy(a,0,data.Scan0,a.Length);b.UnlockBits(data);
  b.Save(Path.Combine(dir,"T_Wheel_"+id+".png"),ImageFormat.Png);b.Dispose();
 }
 static void Paper(){
  Start(768,2);
  g.TranslateTransform(4,9);Arc(ink,0,360,0,357,5);g.TranslateTransform(-4,-9);
  Arc(shell,0,360,0,356,4);Arc(ink,0,360,0,348,1);
  for(int i=0;i<8;i++){
   int m=45*i;
   Arc(i%2==0?0x283e55:0x203347,m-21.9,m+21.9,170,340,3);
   Arc(0x39576a,m-21.3,m+21.3,326,338,2);
   Arc(sea,m-3,m+3,329,336,2);
   Arc(0x507381,m-21.5,m+21.5,173,179,1);
   Arc(shell,m+21.9,m+23.1,323,351,1);
  }
  Arc(sea,0,360,0,162,3);Arc(ink,0,360,0,153,2);Arc(shell,0,360,0,144,3);
  Star(red,384,292,17);Star(ink,346,299,8);Star(ink,422,299,8);
  Line(0xd39764,3,316,425,451,424);
  Finish("Ring",false);
  Start(768,2);
  Arc(ink,-22.9,22.9,163,376,3);
  Arc(sun,-22.1,22.1,169,369,3);
  Arc(red,-21.9,21.9,348,361,3);
  Arc(shell,-21,21,361,368,2);
  Poly(ink,366,204,402,204,384,184);
  Finish("Focus",false);
  Start(256,2);
  Poly(ink,2,15,247,0,256,243,11,255);
  Poly(shell,1,7,249,2,253,222,8,237);
  Finish("Tab",false);
 }
 static void Icon(int i){
  Start(160,2);
  switch(i){
   case 0: // mitten fist
    Turn(80,80,-12);
    Poly(0xe39560,27,57,122,49,130,102,111,120,56,129,26,97);
    Poly(0xffbf80,26,46,127,48,120,98,87,111,53,117,26,93);
    for(int j=0;j<4;j++){
     int x=35+25*j,y=49+(j==1?-11:j==2?-7:0);
     Dot(ink,x,y,32,52);Dot(0xffc68d,x,y,26,46);
    }
    Poly(ink,68,84,111,57,130,60,138,73,115,109,105,96,117,79,91,98);
    Poly(0xffcd91,76,85,113,62,128,65,133,73,113,106,105,101,115,80,91,92);
    Poly(sea,50,114,111,111,114,134,49,135);Line(shell,5,55,125,108,122);break;
   case 1: // squirt toy
    Turn(80,80,-16);Poly(0x1689ab,19,49,125,47,132,83,68,87,54,124,25,122,38,85,17,75);
    Box(red,125,51,17,29);Box(sun,15,43,108,27);Box(shell,23,46,89,5);
    Box(ink,59,80,33,20);Box(shell,65,83,21,11);Box(red,70,82,7,9);
    Dot(sea,51,74,39,39);Star(ink,51,74,14);Line(ink,4,34,109,53,109);break;
   case 2: // beach bat
    Turn(80,80,41);Poly(wood,62,17,83,10,102,16,100,69,89,105,87,144,69,144,68,100,59,61);
    Poly(0xfdd291,63,15,85,11,92,18,91,65,81,109,71,100,61,57);
    Line(red,8,61,38,100,38);Line(red,5,62,51,100,51);
    Box(ink,67,102,23,33);for(int j=0;j<3;j++)Line(sea,4,69,109+j*10,88,105+j*10);
    Box(sun,64,134,29,10);break;
   case 3: // tied water balloon
    Turn(80,80,20);Dot(0x3985cd,79,71,94,105);Dot(0x63d5fb,74,65,82,91);
    Poly(0x3985cd,53,106,106,107,87,131,99,143,61,141,74,129);
    Dot(shell,57,49,17,23);Dot(sky,69,35,9,9);Box(red,68,122,23,8);break;
   case 4: // foam blaster
    Turn(80,80,-22);
    Poly(sun,10,53,38,62,109,54,122,88,89,91,94,116,77,117,67,92,55,95,46,119,32,116,37,83,12,94);
    Box(0xc63739,95,56,48,24);Box(red,137,52,13,32);Box(shell,38,48,62,28);
    Box(blue,66,38,18,13);Box(ink,37,72,63,12);Box(red,46,50,41,18);
    for(int j=0;j<3;j++)Line(shell,4,102+9*j,60,102+9*j,75);
    Star(ink,62,59,8);break;
   case 5: // plunger
    Turn(80,80,-38);Box(wood,70,12,19,107);Box(0xfad898,70,14,8,93);
    Dot(red,80,118,82,72);Box(0xc93e44,31,119,98,17);Box(red,36,117,88,9);
    Dot(shell,62,101,13,9);break;
   case 6: // bubble jet
    Turn(80,80,-16);Poly(plum,18,50,94,52,129,78,89,96,66,91,61,128,33,123,40,95,18,83);
    Dot(sea,71,72,67,64);Dot(ink,71,72,51,46);Dot(sky,71,72,39,36);
    Box(sun,107,60,27,22);Box(pink,125,52,14,39);
    Dot(sky,119,30,23,23);Dot(shell,114,26,9,8);Dot(sea,93,18,14,14);break;
   case 7: // flip flop
    Turn(80,80,29);Dot(sun,80,53,80,85);Dot(0xe38f37,80,113,60,67);
    Poly(sun,40,53,120,53,110,115,51,114);Dot(sun,80,112,59,58);
    Line(ink,18,50,88,77,42,110,85);Line(red,12,50,88,77,42,110,85);Dot(shell,77,41,11,11);break;
   case 8: // phone
    Turn(80,80,13);Box(red,40,12,80,137);Box(ink,44,14,73,132);Box(blue,49,27,62,100);
    Dot(sun,85,60,34,34);Box(sea,49,80,62,47);Line(shell,4,54,87,80,88);Line(shell,4,74,102,105,103);Box(shell,72,132,17,6);break;
   case 9: // shake
    Turn(80,80,11);Line(red,11,82,54,84,19,110,14);Poly(shell,36,47,120,45,111,143,50,144);
    Poly(pink,40,66,118,62,114,118,46,121);Box(sea,28,41,102,14);
    Star(shell,80,92,23);break;
   case 10: // board
    Turn(80,80,37);Box(sea,59,26,44,105);Dot(sea,81,28,44,35);Dot(sea,81,132,44,35);
    for(int j=0;j<2;j++){Box(ink,52,33+84*j,58,7);Box(red,47,26+84*j,14,20);Box(red,101,26+84*j,14,20);}
    Star(sun,81,78,20);break;
   case 11: // pizza
    Turn(80,80,24);Poly(wood,15,39,52,17,117,20,140,34,76,143);
    Poly(sun,23,41,87,22,138,35,76,140);Line(0xe49754,18,17,38,51,23,94,19,140,32);
    Dot(red,65,59,27,27);Dot(red,106,53,25,25);Dot(red,85,93,28,28);break;
   case 12: // portable radio
    Turn(80,80,-11);Line(shell,5,109,65,34,14);Box(ink,14,49,131,80);Box(0x85aabe,18,53,123,70);
    Dot(ink,57,90,57,57);Dot(night,57,90,41,41);Dot(sea,57,90,18,18);Box(ink,97,64,36,14);
    Box(red,111,64,5,14);Dot(sun,114,98,24,24);Box(red,99,39,26,11);break;
   case 13: // donut
    Turn(80,80,-7);Dot(wood,80,82,120,116);Dot(0xffc66f,80,76,116,108);
    Dot(pink,81,73,107,98);Dot(wood,80,75,49,47);Dot(ink,80,80,42,39);
    for(int j=0;j<9;j++){Turn(80,76,40);Line(j%2==0?shell:sea,6,77,35,83,45);}break;
   case 14: // polaroid
    Turn(80,80,13);Poly(shell,19,39,74,39,87,24,120,24,127,40,141,40,140,125,19,122);
    Box(0x324d60,19,66,122,43);Box(red,29,48,18,10);Box(ink,96,33,18,11);
    Dot(ink,83,81,72,72);Dot(blue,83,81,57,57);Dot(0x144369,83,81,41,41);
    Dot(shell,74,73,13,13);break;
   case 15: // rubber duck
    Dot(sun,76,103,116,74);Dot(sun,99,60,71,71);Dot(ink,111,52,11,14);
    Poly(red,118,65,146,58,143,74,124,81);Poly(sun,15,63,63,91,29,110);
    Dot(0xec9129,63,108,55,30);Dot(0xffe46c,63,102,56,32);break;
  }
  Finish(i.ToString("00"),true);
 }
 public static void Make(string path){dir=path;Paper();for(int i=0;i<16;i++)Icon(i);}
}
'@
[ViceWheelArt]::Make($folder.FullName)
Write-Output $folder.FullName

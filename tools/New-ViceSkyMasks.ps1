# Bake tileable angular coverage for the paper sky. R, G and B hold the three
# decks of cut paper, A holds paper tooth. A fresh Output path is required.
param([string]$Output = (Join-Path $PSScriptRoot '..\Saved\PaperSky\T_VV_CloudPlies.png'))
$ErrorActionPreference='Stop'
if (Test-Path -LiteralPath $Output) { throw "Select an unused output path." }
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public static class VVBankMask {
 const int W=4096, H=1024;
 static byte[] pixels=new byte[W*H*4];
 static Random rng=new Random(28306);
 static double R(){return rng.NextDouble();}
 static void Bank(int channel,double yaw,double bottom,double span,double lift,double tilt,int seed) {
  // Coordinates in degrees. Trace the envelope of an asymmetric stack of hand-cut lobes.
  int cols=(int)Math.Ceiling(span*W/360);
  int left=(int)Math.Round((yaw+180)*W/360)-cols/2;
  double h=lift*W/360, baseY=(bottom+4)*W/360, angle=tilt*W/360;
  int n=6+seed%4;
  double[] cx=new double[n],cy=new double[n],rx=new double[n],ry=new double[n];
  double peak=.33+.36*R();
  for(int i=0;i<n;i++){
   double t=(i+.37+R()*.3)/n, edge=Math.Sin(Math.PI*t);
   double size=.17+.26*edge+.65*Math.Exp(-Math.Pow((t-peak)/.21,2));
   cx[i]=t;cy[i]=size*(.28+R()*.23);rx[i]=(.67+R()*.52)/n+.074*size;ry[i]=size*(.28+R()*.32);
   if(i==n-1 || i==0)cy[i]*=.78;
  }
  double scratch=0;
  for(int ix=0;ix<=cols;ix++){
   double x=ix/(double)cols;
   double cap=Math.Pow(Math.Max(0,Math.Sin(x*Math.PI)),.43);
   double yb=baseY+angle*(x-.5);
   double lo=-.084*cap,hi=.13*cap;
   for(int i=0;i<n;i++){
    double z=(x-cx[i])/rx[i]; if(Math.Abs(z)>1)continue;
    double y=ry[i]*Math.Sqrt(1-z*z);
    hi=Math.Max(hi,cy[i]+y); lo=Math.Min(lo,cy[i]-.48*y-.11);
   }
   scratch=.76*scratch+(R()-.5)*.8;
   double trim=Math.Min(1,cap*1.8);
   double top=yb+h*hi*trim+scratch+.58*Math.Sin(ix/9.1+seed);
   double low=yb+h*lo+scratch*.65+.76*Math.Sin(ix/18.4);
   double under=yb+cap*(.044*h+.034*h*Math.Sin(10*x+seed))+.67*scratch;
   double mid=lo+(hi-lo)*.35;
   double lip=yb+mid*trim*h+.065*h*Math.Sin(10*x+seed)+.06*h*Math.Sin(18*x-.4)+scratch;
   double depth=Math.Max(1.4,Math.Min(6,h*.042));
   int col=(left+ix+W)%W;
   for(int j=Math.Max(0,(int)(low-depth-1));j<=Math.Min(H-1,(int)Math.Ceiling(top));j++){
    if(j<low-depth || j>top)continue;
    int code=j<low?28:j>top-depth*.77?254:j<under?91:j<lip?161:218;
    int q=4*(j*W+col)+(2-channel);
    pixels[q]=Math.Max(pixels[q],(byte)code);
   }
  }
 }
 public static void Bake(string path) {
  for(int i=3;i<pixels.Length;i+=4)pixels[i]=(byte)(30+98*R()+98*R());
  // Lower banks: leave room between the individual stacks.
  double[,] banks={{-167,10,22,7},{-134,21,35,12},{-99,9,25,6},{-75,25,32,14},
  {-46,12,20,9},{-22,29,27,6},{4,10,26,11},{32,19,32,12},{50,8,18,4},
  {91,18,27,8},{119,12,36,14},{147,30,26,6},{171,14,20,5}};
  for(int i=0;i<banks.GetLength(0);i++)Bank(0,banks[i,0],banks[i,1],banks[i,2],banks[i,3],R()*1.8-.9,30+i);
  for(int i=0;i<24;i++)Bank(1,-179+15*i+R()*6,3+R()*5,7+R()*11,1.2+R()*3.5,R()*.5-.25,i);
  for(int i=0;i<13;i++)Bank(1,-177+27*i+R()*7,23+R()*17,10+R()*22,1.8+R()*4.1,R()*3-1.5,i+32);
  for(int i=0;i<7;i++)Bank(1,-156+i*53,46+R()*14,31+R()*18,6+R()*9,R()*3.1-1.4,i);
  for(int i=0;i<38;i++)Bank(2,-180+9.48*i,.05+R()*.7,11+R()*14,1.5+R()*3.4,R()*.45-.2,33+i);
  for(int i=0;i<12;i++)Bank(2,-162+i*30,17+R()*5.5,32+R()*25,18+R()*14,R()*3-1.5,27+i);
  using(var tex=new Bitmap(W,H,PixelFormat.Format32bppArgb)){
   var d=tex.LockBits(new Rectangle(0,0,W,H),ImageLockMode.WriteOnly,PixelFormat.Format32bppArgb);
   Marshal.Copy(pixels,0,d.Scan0,pixels.Length);tex.UnlockBits(d);tex.Save(path,ImageFormat.Png);
  }
 }
}
'@
[VVBankMask]::Bake($Output)

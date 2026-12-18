#include "VVGameOptions.h"

#include "AudioDevice.h"
#include "AudioDeviceHandle.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "Scalability.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"
#if PLATFORM_WINDOWS
#include "DLSSLibrary.h"
#endif

namespace VVOptions
{
namespace
{
constexpr const TCHAR* Section = TEXT("ViceVersa.GameSettings");
enum EPage { Display, Rendering, Graphics, Audio, Controls, Accessibility, NumPages };
const TCHAR* const Pages[] = { TEXT("Display"), TEXT("Rendering"), TEXT("Graphics"), TEXT("Audio"), TEXT("Controls"), TEXT("Accessibility") };

enum EOption
{
	Window, Resolution, Sync, FrameCap, HDR, Brightness, FieldOfView,
	GraphicsAPI, Upscaler, UpscaleMode, RenderScale, Sharpen, LumenMode, RayTrace, RayShadows, MotionBlur, Bloom,
	Preset, Distance, Textures, Shadows, Lighting, Reflections, Effects, Post, Foliage, Shading, Terrain, Edges,
	Master, Music, Dialogue, Sfx, Mute,
	Sensitivity, InvertY, PadSpeed, DeadZone, PadInvert,
	HighContrast, LargeType, BlurMenu, ColorFilter, FilterStrength,
	Count
};
struct FRow
{
	EPage Page;
	const TCHAR* Key;
	const TCHAR* Label;
	int32 Min, Max, Step, Initial;
	const TCHAR* Hint;
};
#define VV_ROW(page,id,title,min,max,step,initial,help) {page,TEXT(#id),TEXT(title),min,max,step,initial,TEXT(help)}
const FRow Rows[] = {
	VV_ROW(Display, Window,"Window mode",0,2,1,1,"Select a display mode. Confirm your choice within 15 seconds."),
	VV_ROW(Display, Resolution,"Resolution",0,0,1,0,"Borderless uses the desktop resolution."),
	VV_ROW(Display, Sync,"Vertical sync",0,1,1,0,"Synchronize presentation to the display to prevent tearing."),
	VV_ROW(Display, FrameCap,"Frame limit",0,9,1,0,"Limit frames per second to reduce power use and stabilize frame times."),
	VV_ROW(Display, HDR,"HDR output",0,1,1,0,"Requires HDR enabled on a compatible display in standalone play."),
	VV_ROW(Display, Brightness,"Brightness",70,130,5,100,"Lighten or darken midtones without changing the interface."),
	VV_ROW(Display, FieldOfView,"Field of view",60,110,5,75,"Adjust the width of the on-foot camera view."),
	VV_ROW(Rendering, GraphicsAPI,"Graphics API",0,1,1,1,"DirectX 12 or Vulkan. Takes effect after a restart."),
	VV_ROW(Rendering, Upscaler,"Anti-aliasing / upscaling",0,4,1,2,"Select a single upscaler. DLSS requires a supported NVIDIA RTX GPU."),
	VV_ROW(Rendering, UpscaleMode,"Upscaler quality",0,4,1,1,"Native AA renders at full resolution. Performance uses fewer pixels."),
	VV_ROW(Rendering, RenderScale,"Render scale",50,100,5,100,"Select internal resolution for FXAA, TAA or TSR. Other modes set it automatically."),
	VV_ROW(Rendering, Sharpen,"Sharpness",0,100,5,0,"Add definition to paper edges after upscaling."),
	VV_ROW(Rendering, LumenMode,"Lumen mode",0,2,1,1,"Lumen Lite is the default and uses less video memory. Full Lumen needs more video memory."),
	VV_ROW(Rendering, RayTrace,"Hardware ray tracing",0,1,1,1,"Use hardware rays for Lumen on lit surfaces. Unlit paper keeps its flat color."),
	VV_ROW(Rendering, RayShadows,"Ray-traced shadows",0,1,1,0,"Use ray-traced shadows on supported lights. Requires hardware ray tracing."),
	VV_ROW(Rendering, MotionBlur,"Motion blur",0,100,5,0,"Adjust camera motion blur. Zero keeps paper edges crisp."),
	VV_ROW(Rendering, Bloom,"Bloom",0,100,5,0,"Control the glow around bright objects."),
	VV_ROW(Graphics, Preset,"Quality preset",0,4,1,3,"Change all graphics quality groups together. Adjust individual rows for a custom mix."),
	VV_ROW(Graphics, Distance,"View distance",0,4,1,3,"Adjust how far away objects remain visible."),
	VV_ROW(Graphics, Textures,"Textures",0,4,1,3,"Higher settings reserve more video memory for texture detail."),
	VV_ROW(Graphics, Shadows,"Shadows",0,4,1,3,"Adjust shadow detail and draw distance."),
	VV_ROW(Graphics, Lighting,"Global illumination",0,4,1,1,"Medium is Lumen Lite. High and above use full Lumen indirect lighting."),
	VV_ROW(Graphics, Reflections,"Reflections",0,4,1,1,"Medium uses screen-space reflections. High and above use Lumen reflections."),
	VV_ROW(Graphics, Effects,"Effects",0,4,1,3,"Adjust particle and material effect detail."),
	VV_ROW(Graphics, Post,"Post processing",0,4,1,3,"Control the quality of camera effects."),
	VV_ROW(Graphics, Foliage,"Foliage",0,4,1,3,"Adjust density on foliage that supports scalability."),
	VV_ROW(Graphics, Shading,"Shading",0,4,1,3,"Control surface shading detail."),
	VV_ROW(Graphics, Terrain,"Landscape",0,4,1,3,"Adjust terrain detail."),
	VV_ROW(Graphics, Edges,"Anti-aliasing quality",0,4,1,3,"Control edge smoothing quality for Unreal anti-aliasing."),
	VV_ROW(Audio, Master,"Master volume",0,100,5,100,"Set the overall game volume."),
	VV_ROW(Audio, Music,"Music",0,100,5,80,"Set the volume of the music channel."),
	VV_ROW(Audio, Dialogue,"Dialogue",0,100,5,100,"Set the level of spoken dialogue."),
	VV_ROW(Audio, Sfx,"Sound effects",0,100,5,100,"Set effects, ringtones and notifications."),
	VV_ROW(Audio, Mute,"Mute all audio",0,1,1,0,"Silence the game without changing the mix."),
	VV_ROW(Controls, Sensitivity,"Mouse sensitivity",10,300,5,100,"Adjust horizontal and vertical look speed."),
	VV_ROW(Controls, InvertY,"Invert mouse Y",0,1,1,0,"Reverse vertical camera movement."),
	VV_ROW(Controls, PadSpeed,"Right stick sensitivity",10,250,5,100,"Adjust on-foot controller look speed."),
	VV_ROW(Controls, DeadZone,"Right stick dead zone",0,40,1,12,"Ignore small movements near the center of the stick."),
	VV_ROW(Controls, PadInvert,"Invert stick Y",0,1,1,0,"Reverse vertical look on the controller."),
	VV_ROW(Accessibility, HighContrast,"High contrast menu",0,1,1,0,"Increase contrast on this settings screen."),
	VV_ROW(Accessibility, LargeType,"Larger settings text",0,1,1,0,"Enlarge the labels and values in this menu."),
	VV_ROW(Accessibility, BlurMenu,"Pause background blur",0,1,1,1,"Blur the scene behind the pause menu the next time you open it."),
	VV_ROW(Accessibility, ColorFilter,"Color vision correction",0,3,1,0,"Correct game-view colors for red, green or blue deficiency."),
	VV_ROW(Accessibility, FilterStrength,"Correction strength",0,10,1,5,"Adjust the strength of color vision correction.")
};
#undef VV_ROW
static_assert(UE_ARRAY_COUNT(Rows) == Count);

const int32 Caps[] = {0,30,45,60,75,90,120,144,165,240};
using FLevels = Scalability::FQualityLevels;
int32 FLevels::* const Groups[] = {
	&FLevels::ViewDistanceQuality, &FLevels::TextureQuality, &FLevels::ShadowQuality,
	&FLevels::GlobalIlluminationQuality, &FLevels::ReflectionQuality, &FLevels::EffectsQuality,
	&FLevels::PostProcessQuality, &FLevels::FoliageQuality, &FLevels::ShadingQuality,
	&FLevels::LandscapeQuality, &FLevels::AntiAliasingQuality
};
static_assert(UE_ARRAY_COUNT(Groups)==Edges-Distance+1);
struct FProfile
{
	int32 V[Count]{};
	int32& operator[](int32 I) { return V[I]; }
	int32 operator[](int32 I) const { return V[I]; }
	bool Custom() const
	{
		for (int32 I=Distance; I<=Edges; ++I) if (V[I]!=V[Preset]) return true;
		return false;
	}
};

int32 ModeFrom(const FProfile& P)
{
	if (!P[RayTrace]) return 0;
	return P[Lighting]<=1 && P[Reflections]<=1 ? 1 : 2;
}
void ApplyMode(FProfile& P, int32 Mode)
{
	P[RayTrace]=Mode==0 ? 0 : 1;
	P[Lighting]=Mode==2 ? 3 : 1;
	P[Reflections]=Mode==2 ? 3 : 1;
}

TWeakObjectPtr<AActor> Owner;
TWeakObjectPtr<UCameraComponent> View;
TWeakObjectPtr<UUserWidget> ParentMenu;
TWeakObjectPtr<UGameViewportClient> Viewport;
TSharedPtr<class SGameOptions> Panel;
FProfile Saved, Defaults;
TArray<FIntPoint> Modes;
FLevels PreviousQuality;
TMap<FString,FString> PreviousCVars;
bool bPIE = false, bDLSS = false, bFSR = false, bRT = false, bHDR = false;
bool bPushedMix = false;
constexpr const TCHAR* FsrOn = TEXT("r.FidelityFX.FSR.Enabled");
constexpr const TCHAR* FsrMode = TEXT("r.FidelityFX.FSR.QualityMode");
constexpr const TCHAR* DlssOn = TEXT("r.NGX.DLSS.Enable");
constexpr const TCHAR* Percentage = TEXT("r.ScreenPercentage");
IConsoleVariable* CVar(const TCHAR* Key) { return IConsoleManager::Get().FindConsoleVariable(Key); }
int32 ReadInt(const TCHAR* Key) { auto* Var=CVar(Key); return Var ? Var->GetInt() : 0; }
template<typename T> void Set(const TCHAR* Key, T Value)
{
	if (auto* Var=CVar(Key)) Var->SetWithCurrentPriority(Value);
}
UGameUserSettings* System() { return GEngine->GetGameUserSettings(); }
bool CanPickAPI() { return !bPIE && !GIsEditor; }
void ParseArgs(const FString& Cmd, TArray<FString>& Tokens)
{
	FString Token;
	bool bInQuotes = false;
	for (int32 I = 0; I < Cmd.Len(); ++I)
	{
		const TCHAR C = Cmd[I];
		if (C == TEXT('\\'))
		{
			int32 J = I;
			while (J < Cmd.Len() && Cmd[J] == TEXT('\\')) ++J;
			for (int32 K = I; K < J; ++K) Token.AppendChar(Cmd[K]);
			if (J < Cmd.Len() && Cmd[J] == TEXT('"'))
			{
				Token.AppendChar(TEXT('"'));
				if (((J - I) & 1) == 0) bInQuotes = !bInQuotes;
				I = J;
			}
			else
			{
				I = J - 1;
			}
			continue;
		}
		if (C == TEXT('"'))
		{
			bInQuotes = !bInQuotes;
			Token.AppendChar(C);
			continue;
		}
		if (FChar::IsWhitespace(C) && !bInQuotes)
		{
			if (!Token.IsEmpty())
			{
				Tokens.Add(Token);
				Token.Reset();
			}
			continue;
		}
		Token.AppendChar(C);
	}
	if (!Token.IsEmpty()) Tokens.Add(Token);
}
bool IsAPIFlag(const FString& Arg)
{
	FString Value = Arg;
	Value.ReplaceInline(TEXT("\""), TEXT(""));
	return Value.Equals(TEXT("-vulkan"), ESearchCase::IgnoreCase)
		|| Value.Equals(TEXT("-dx12"), ESearchCase::IgnoreCase)
		|| Value.Equals(TEXT("-d3d12"), ESearchCase::IgnoreCase)
		|| Value.Equals(TEXT("-dx11"), ESearchCase::IgnoreCase)
		|| Value.Equals(TEXT("-d3d11"), ESearchCase::IgnoreCase);
}
FString RestartArgs(int32 API)
{
	TArray<FString> Tokens;
	ParseArgs(FCommandLine::Get(), Tokens);
	if (Tokens.Num() > 0)
	{
		FString First = Tokens[0];
		First.ReplaceInline(TEXT("\""), TEXT(""));
		const FString ExePath = FPlatformProcess::ExecutablePath();
		const FString ExeName = FPaths::GetCleanFilename(ExePath);
		if (First.Equals(ExePath, ESearchCase::IgnoreCase) || First.Equals(ExeName, ESearchCase::IgnoreCase)
			|| (First.EndsWith(TEXT(".exe"), ESearchCase::IgnoreCase) && (First.Contains(TEXT("\\")) || First.Contains(TEXT("/")))))
			Tokens.RemoveAt(0);
	}
	Tokens.RemoveAll([](const FString& Arg) { return IsAPIFlag(Arg); });
	FString Args = API == 0 ? TEXT("-vulkan") : TEXT("-dx12");
	for (const FString& Arg : Tokens)
	{
		Args += TEXT(" ");
		Args += Arg;
	}
	return Args;
}
int32 MaxFor(int32 I) { return I==Resolution ? Modes.Num()-1 : Rows[I].Max; }
bool Available(int32 I, const FProfile& P)
{
	switch (I)
	{
	case Window: return !bPIE;
	case GraphicsAPI: return CanPickAPI();
	case Resolution: return !bPIE && P[Window]!=1 && Modes.Num()>1;
	case HDR: return bHDR;
	case UpscaleMode: return P[Upscaler]>=3;
	case RenderScale: return P[Upscaler]<3;
	case LumenMode: return bRT;
	case RayTrace: return bRT;
	case RayShadows: return bRT && P[RayTrace];
	case FilterStrength: return P[ColorFilter]!=0;
	default: return true;
	}
}

void ApplyMix(const FProfile& P)
{
	if (!Owner.IsValid()) return;
	UWorld* World=Owner->GetWorld();
	if (FAudioDeviceHandle Device=World->GetAudioDevice())
	{
		Device->SetTransientPrimaryVolume(P[Mute] ? 0.f : P[Master]*.01f);
	}
	auto* Mix=LoadObject<USoundMix>(nullptr,TEXT("/Game/ViceVersa/Audio/SMix_VV.SMix_VV"));
	if (!Mix) return;
	const TCHAR* Channels[]={TEXT("Music"),TEXT("Dialogue"),TEXT("Effects")};
	for (int32 I=0;I<3;++I)
	{
		const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Audio/SC_VV_%s.SC_VV_%s"),Channels[I],Channels[I]);
		if (auto* Channel=LoadObject<USoundClass>(nullptr,*Path))
			UGameplayStatics::SetSoundMixClassOverride(World,Mix,Channel,P[Music+I]*.01f,1.f,.08f,true);
	}
	if (!bPushedMix)
	{
		UGameplayStatics::PushSoundMixModifier(World,Mix);
		bPushedMix=true;
	}
}

void ApplyRendering(FProfile& P)
{
	// Release the previous temporal upscaler before the new one claims the view.
	if (bFSR && ReadInt(FsrOn)) Set(FsrOn,0);
#if PLATFORM_WINDOWS
	if (bDLSS && ReadInt(DlssOn)) UDLSSLibrary::EnableDLSS(false);
#endif
	if ((P[Upscaler]==3 && !bDLSS) || (P[Upscaler]==4 && !bFSR)) P[Upscaler]=2;
	if (!bRT) P[RayTrace]=0;
	P[LumenMode]=ModeFrom(P);
	if (bRT)
	{
		Set(TEXT("r.RayTracing.Enable"),P[RayTrace]);
		Set(TEXT("r.Lumen.HardwareRayTracing"),P[RayTrace]);
		Set(TEXT("r.RayTracing.Shadows"),P[RayTrace] ? P[RayShadows] : 0);
	}
	Set(TEXT("r.Tonemapper.Sharpen"),P[Sharpen]*.01f);
	float Percent=static_cast<float>(P[RenderScale]);
#if PLATFORM_WINDOWS
	if (P[Upscaler]==3)
	{
		const UDLSSMode Quality[]={UDLSSMode::DLAA,UDLSSMode::Quality,UDLSSMode::Balanced,UDLSSMode::Performance,UDLSSMode::UltraPerformance};
		FVector2D Size(System()->GetScreenResolution());
		if (auto* Client=Owner->GetWorld()->GetGameViewport()) Client->GetViewportSize(Size);
		if (Size.X<1 || Size.Y<1) Size=FVector2D(System()->GetDesktopResolution());
		bool bSupported=false, bFixed=false;
		float Optimal=0,Low=0,High=0,Sharpness=0;
		UDLSSLibrary::GetDLSSModeInformation(Quality[P[UpscaleMode]],Size,bSupported,Optimal,bFixed,Low,High,Sharpness);
		if (bSupported && Optimal>0)
		{
			UDLSSLibrary::EnableDLSS(true);
			Percent=Optimal;
		}
		else P[Upscaler]=2;
	}
#endif
	Set(TEXT("r.AntiAliasingMethod"),P[Upscaler]==0 ? 1 : (P[Upscaler]==2 ? 4 : 2));
	Set(TEXT("r.TemporalAA.Upscaler"),1);
	Set(TEXT("r.TemporalAA.Upsampling"),1);
	if (P[Upscaler]==4)
	{
		Set(FsrMode,P[UpscaleMode]);
		Set(FsrOn,1);
		// PIE skips the plugin's editor-wide screen percentage override.
		const float Ratios[]={1.f,1.5f,1.7f,2.f,3.f};
		Percent=100.f/Ratios[P[UpscaleMode]];
	}
	Set(Percentage,Percent);
	UE_LOG(LogTemp,Display,TEXT("VV rendering: method %d, DLSS %d, FSR %d, %.1f%%, RT %d"),P[Upscaler],ReadInt(DlssOn),ReadInt(FsrOn),Percent,ReadInt(TEXT("r.RayTracing.Enable")));
}

void ApplyProfile(FProfile& P, bool bSave)
{
	UGameUserSettings* Pref=System();
	FLevels Level=Scalability::GetQualityLevels();
	for (int32 I=Distance; I<=Edges; ++I) Level.*Groups[I-Distance]=P[I];
	if (bPIE)
	{
		Scalability::SetQualityLevels(Level);
		Set(TEXT("r.VSync"),P[Sync]);
		Set(TEXT("t.MaxFPS"),float(Caps[P[FrameCap]]));
	}
	else
	{
		Pref->ScalabilityQuality=Level;
		Pref->SetFrameRateLimit(float(Caps[P[FrameCap]]));
		Pref->SetVSyncEnabled(P[Sync]!=0);
		Pref->SetDynamicResolutionEnabled(false);
		Pref->ApplyNonResolutionSettings();
		if (bHDR && Pref->IsHDREnabled()!=bool(P[HDR])) Pref->EnableHDRDisplayOutput(P[HDR]!=0);
		if (bSave) Pref->SaveSettings();
	}
	ApplyRendering(P);
	if (View.IsValid())
	{
		View->SetFieldOfView(float(P[FieldOfView]));
		auto& PostFX=View->PostProcessSettings;
		PostFX.bOverride_ColorGamma=true;
		PostFX.ColorGamma=FVector4(1.,1.,1.,P[Brightness]*.01);
		PostFX.bOverride_MotionBlurAmount=true;
		PostFX.MotionBlurAmount=P[MotionBlur]*.01f;
		PostFX.bOverride_BloomIntensity=true;
		PostFX.BloomIntensity=P[Bloom]*.01f;
	}
	ApplyMix(P);
	if (P[ColorFilter] || Saved[ColorFilter])
		UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(static_cast<EColorVisionDeficiency>(P[ColorFilter]),float(P[FilterStrength]),true,false);
	if (bSave)
	{
		// Video mode and resolution are confirmed and saved by UGameUserSettings itself.
		for (int32 I=Sync; I<Count; ++I) GConfig->SetInt(Section,Rows[I].Key,P[I],GGameUserSettingsIni);
		GConfig->Flush(false,GGameUserSettingsIni);
	}
	Saved=P;
	UE_LOG(LogTemp,Display,TEXT("VV settings %s: FOV %d, master %d, dialogue %d, effects %d, mute %d, API %s"),bSave?TEXT("saved"):TEXT("loaded"),P[FieldOfView],P[Master],P[Dialogue],P[Sfx],P[Mute],P[GraphicsAPI]==0?TEXT("Vulkan"):TEXT("DirectX 12"));
}

void PreviewDisplay(const FProfile& P)
{
	System()->SetFullscreenMode(static_cast<EWindowMode::Type>(P[Window]));
	System()->SetScreenResolution(P[Window]==1 ? System()->GetDesktopResolution() : Modes[P[Resolution]]);
	System()->ApplyResolutionSettings(false);
}

FString ValueText(int32 I,const FProfile& P)
{
	const int32 V=P[I];
	const TCHAR* WindowNames[]={TEXT("Fullscreen"),TEXT("Borderless"),TEXT("Windowed")};
	const TCHAR* Methods[]={TEXT("FXAA"),TEXT("TAA"),TEXT("Unreal TSR"),TEXT("NVIDIA DLSS"),TEXT("AMD FSR")};
	const TCHAR* Quality[]={TEXT("Low"),TEXT("Medium"),TEXT("High"),TEXT("Epic"),TEXT("Cinematic")};
	const TCHAR* Scales[]={TEXT("Native AA"),TEXT("Quality"),TEXT("Balanced"),TEXT("Performance"),TEXT("Ultra performance")};
	const TCHAR* Filters[]={TEXT("Off"),TEXT("Deuteranopia"),TEXT("Protanopia"),TEXT("Tritanopia")};
	if (I>=Preset && I<=Edges) return I==Preset && P.Custom() ? TEXT("Custom") : Quality[V];
	switch (I)
	{
	case Window: return bPIE ? TEXT("Editor viewport") : WindowNames[V];
	case GraphicsAPI: return CanPickAPI() ? (V==0 ? TEXT("Vulkan") : TEXT("DirectX 12")) : TEXT("Editor");
	case Resolution:
	{
		FIntPoint Size=P[Window]==1 ? System()->GetDesktopResolution() : Modes[V];
		if (bPIE && Viewport.IsValid())
		{
			FVector2D Pix=FVector2D::ZeroVector;
			Viewport->GetViewportSize(Pix);
			Size=FIntPoint(int32(Pix.X),int32(Pix.Y));
		}
		return FString::Printf(TEXT("%d x %d"),Size.X,Size.Y);
	}
	case FrameCap: return V ? FString::Printf(TEXT("%d FPS"),Caps[V]) : FString(TEXT("Unlimited"));
	case HDR: if (!bHDR) return TEXT("Unavailable"); break;
	case FieldOfView: return FString::Printf(TEXT("%d deg"),V);
	case Upscaler: return Methods[V];
	case UpscaleMode:
		if (P[Upscaler]<3) return TEXT("Manual scale");
		return V==0 && P[Upscaler]==3 ? TEXT("DLAA") : Scales[V];
	case RenderScale: if (P[Upscaler]>=3) return TEXT("Automatic"); break;
	case LumenMode:
	{
		const TCHAR* Lumen[]={TEXT("Ray tracing off"),TEXT("Lumen Lite"),TEXT("Full Lumen")};
		return Lumen[FMath::Clamp(V,0,2)];
	}
	case RayTrace: if (!bRT) return TEXT("Unavailable"); break;
	case RayShadows: if (!P[RayTrace]) return TEXT("Off"); break;
	case ColorFilter: return Filters[V];
	case FilterStrength: return FString::Printf(TEXT("%d / 10"),V);
	default: break;
	}
	if (Rows[I].Max==1) return V ? TEXT("On") : TEXT("Off");
	return FString::Printf(TEXT("%d%%"),V);
}

const FLinearColor Plum(.023f,.014f,.047f), Paper(.985f,.900f,.732f), Coral(.98f,.24f,.15f);
const FLinearColor Sun(1.f,.65f,.087f), Mint(.22f,.86f,.67f), PanelInk(.052f,.035f,.088f);

class SGameOptions final : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SGameOptions) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&)
	{
		Draft=Saved;
		ChildSlot
		[
			SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.BorderBackgroundColor(FLinearColor(.009f,.005f,.022f,.73f)).Padding(10)
			[
				SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
				[
					SNew(SBox).WidthOverride(1260).HeightOverride(838)
					[
						SAssignNew(Frame,SVerticalBox)
					]
				]
			]
		];
		SelectPage(0);
	}
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnMouseButtonDown(const FGeometry&,const FPointerEvent&) override
	{
		return FReply::Handled().SetUserFocus(SharedThis(this));
	}
	virtual FReply OnKeyDown(const FGeometry&,const FKeyEvent& Event) override
	{
		const FKey K=Event.GetKey();
		if (K==EKeys::P || K==EKeys::Escape || K==EKeys::Gamepad_FaceButton_Right || K==EKeys::Gamepad_Special_Right)
		{
			if (!Event.IsRepeat()) { if (Deadline>0) CancelPreview(); else Dismiss(); }
		}
		else if (K==EKeys::Enter || K==EKeys::Gamepad_FaceButton_Left || (Deadline>0 && K==EKeys::Gamepad_FaceButton_Bottom))
		{
			if (!Event.IsRepeat()) Commit();
		}
		else if (Deadline<=0)
		{
			if (K==EKeys::Q || K==EKeys::Gamepad_LeftShoulder) SelectPage(Page-1);
			else if (K==EKeys::E || K==EKeys::Gamepad_RightShoulder) SelectPage(Page+1);
			else if (K==EKeys::Down || K==EKeys::Gamepad_DPad_Down) MoveRow(1);
			else if (K==EKeys::Up || K==EKeys::Gamepad_DPad_Up) MoveRow(-1);
			else if (K==EKeys::Left || K==EKeys::Gamepad_DPad_Left) Change(Selected,-1);
			else if (K==EKeys::Right || K==EKeys::Gamepad_DPad_Right || K==EKeys::Gamepad_FaceButton_Bottom) Change(Selected,1);
			else if (K==EKeys::R || K==EKeys::Gamepad_FaceButton_Top) ResetPage();
		}
		return FReply::Handled();
	}

	virtual void Tick(const FGeometry& Geometry, const double Time, const float Delta) override
	{
		SCompoundWidget::Tick(Geometry,Time,Delta);
		if (Deadline>0 && FPlatformTime::Seconds()>=Deadline) CancelPreview();
	}

	void CancelPreview()
	{
		if (Deadline<=0) return;
		Deadline=0;
		PreviewDisplay(Saved);
		Draft[Window]=Saved[Window];
		Draft[Resolution]=Saved[Resolution];
		Notice=TEXT("Display changes reverted");
		DrawPage();
	}

private:
	TSharedPtr<SVerticalBox> Frame;
	FProfile Draft;
	int32 Page=0, Selected=0;
	double Deadline=0;
	FString Notice;

	void SelectPage(int32 NewPage)
	{
		Page=(NewPage+NumPages)%NumPages;
		for (int32 I=0;I<Count;++I)
			if (Rows[I].Page==Page && Available(I,Draft)) { Selected=I; break; }
		Notice.Reset();
		DrawPage();
	}
	void MoveRow(int32 Step)
	{
		for (int32 N=0;N<Count;++N)
		{
			Selected=(Selected+Step+Count)%Count;
			if (Rows[Selected].Page==Page && Available(Selected,Draft)) break;
		}
		DrawPage();
	}
	void Change(int32 I,int32 Step)
	{
		Selected=I;
		if (Available(I,Draft))
		{
			const auto& R=Rows[I];
			do
			{
				int32 NewValue=Draft[I]+Step*R.Step;
				if (R.Step>1 || I==DeadZone || I==FilterStrength) NewValue=FMath::Clamp(NewValue,R.Min,MaxFor(I));
				else if (NewValue>MaxFor(I)) NewValue=R.Min;
				else if (NewValue<R.Min) NewValue=MaxFor(I);
				Draft[I]=NewValue;
			} while (I==Upscaler && ((Draft[I]==3 && !bDLSS) || (Draft[I]==4 && !bFSR)));
			if (I==LumenMode) ApplyMode(Draft,Draft[I]);
			if (I==Preset) for (int32 J=Distance;J<=Edges;++J) Draft[J]=Draft[Preset];
			if (I==Preset || I==RayTrace || I==Lighting || I==Reflections) Draft[LumenMode]=ModeFrom(Draft);
			Notice=TEXT("Unsaved changes");
		}
		DrawPage();
	}
	void ResetPage()
	{
		for (int32 I=0;I<Count;++I) if (Rows[I].Page==Page) Draft[I]=Defaults[I];
		Draft[LumenMode]=ModeFrom(Draft);
		Notice=TEXT("Page defaults selected");
		DrawPage();
	}
	void Commit()
	{
		if (!bPIE && Deadline<=0 && (Draft[Window]!=Saved[Window] || Draft[Resolution]!=Saved[Resolution]))
		{
			PreviewDisplay(Draft);
			Deadline=FPlatformTime::Seconds()+15.;
			DrawPage();
			return;
		}
		if (Deadline>0)
		{
			Deadline=0;
			System()->ConfirmVideoMode();
			if (Draft[Window]==1) Draft[Resolution]=Modes.IndexOfByKey(System()->GetDesktopResolution());
		}
		const int32 Requested=Draft[Upscaler];
		ApplyProfile(Draft,true);
		if (CanPickAPI() && Saved[GraphicsAPI]!=RunningAPI())
			Notice=Saved[GraphicsAPI]==0?TEXT("Restart required for Vulkan"):TEXT("Restart required for DirectX 12");
		else
			Notice=Requested==Draft[Upscaler]?TEXT("Settings saved"):TEXT("Unavailable mode. Using TSR");
		DrawPage();
	}

	FLinearColor Ink() const { return Draft[HighContrast] ? FLinearColor::Black : Plum; }
	FLinearColor Cream() const { return Draft[HighContrast] ? FLinearColor::White : Paper; }
	TSharedRef<SWidget> Label(const FString& Copy,int32 Points,FLinearColor Dye,bool bBold=true)
	{
		return SNew(STextBlock).Text(FText::FromString(Copy))
			.Font(FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular",Points)).ColorAndOpacity(Dye);
	}
	TSharedRef<SWidget> Card(FLinearColor Dye,TSharedRef<SWidget> Inside,FMargin Inset=FMargin(0))
	{
		return SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Dye)
			.Padding(Inset).VAlign(VAlign_Center)[ Inside ];
	}
	TSharedRef<SWidget> Button(const FString& Copy, FLinearColor Fill, FLinearColor Dye, int32 Points,TFunction<void()> Fn,bool bLeft=false)
	{
		return SNew(SButton).ButtonStyle(FCoreStyle::Get(),"NoBorder").IsFocusable(false)
			.ContentPadding(0).HAlign(HAlign_Fill).VAlign(VAlign_Fill)
			.OnClicked_Lambda([Fn=MoveTemp(Fn)]{ Fn(); return FReply::Handled(); })
			[
				SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(Fill).Padding(FMargin(bLeft ? 16.f:4.f,0))
				.HAlign(bLeft ? HAlign_Left : HAlign_Center).VAlign(VAlign_Center)
				[ Label(Copy,Points,Dye) ]
			];
	}
	TSharedRef<SWidget> OptionRow(int32 I)
	{
		const bool bSelected=Selected==I;
		const bool bCan=Available(I,Draft);
		const FLinearColor Fill=bSelected?Sun:(Draft[HighContrast]?FLinearColor::Black:PanelInk);
		const FLinearColor Dye=bSelected?Plum:(bCan?Cream():FLinearColor(.43f,.39f,.48f));
		const FLinearColor Arrow=bSelected?Plum:(bCan?Mint:Dye);
		const int32 Points=Draft[LargeType]?21:18;
		return SNew(SHorizontalBox)
			+SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(7)[ Card(bSelected?Coral:Fill,SNullWidget::NullWidget) ] ]
			+SHorizontalBox::Slot().FillWidth(1)[ Button(Rows[I].Label,Fill,Dye,Points,[this,I]{Change(I,1);},true) ]
			+SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(60)[ Button(bCan?TEXT("<"):TEXT(""),Fill,Arrow,21,[this,I]{Change(I,-1);}) ] ]
			+SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(295)[ Button(ValueText(I,Draft),Fill,Dye,Points,[this,I]{Change(I,1);}) ] ]
			+SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(60)[ Button(bCan?TEXT(">"):TEXT(""),Fill,Arrow,21,[this,I]{Change(I,1);}) ] ];
	}

	void DrawPage()
	{
		Frame->ClearChildren();
		const auto Body=SNew(SVerticalBox);
		Frame->AddSlot().AutoHeight()[ SNew(SBox).HeightOverride(8)[ Card(Coral,SNullWidget::NullWidget) ] ];
		Frame->AddSlot().FillHeight(1)[ Card(Ink(),Body,FMargin(32,20)) ];
		if (Deadline>0)
		{
			Body->AddSlot().AutoHeight()[ Label(TEXT("Keep these display settings?"),32,Sun) ];
			Body->AddSlot().AutoHeight().Padding(0,12)
			[ SNew(STextBlock).Font(FCoreStyle::GetDefaultFontStyle("Regular",19)).ColorAndOpacity(Cream())
				.Text_Lambda([this]{ return FText::FromString(FString::Printf(TEXT("Restoring the previous display in %d seconds"),FMath::CeilToInt(Deadline-FPlatformTime::Seconds()))); }) ];
			Body->AddSlot().AutoHeight()[ SNew(SBox).HeightOverride(60)[ Button(TEXT("Keep  /  Enter"),Mint,Plum,19,[this]{Commit();}) ] ];
			Body->AddSlot().AutoHeight().Padding(0,8)[ SNew(SBox).HeightOverride(60)[ Button(TEXT("Revert  /  P"),Cream(),Plum,19,[this]{CancelPreview();}) ] ];
			return;
		}
		const auto Nav=SNew(SVerticalBox);
		const auto List=SNew(SVerticalBox);
		const auto Lower=SNew(SHorizontalBox);
		const auto LeftTitle=SNew(SHorizontalBox);
		LeftTitle->AddSlot().AutoWidth().VAlign(VAlign_Center)[ Card(Coral,Label(TEXT("VICE VERSA"),15,Plum),FMargin(10,6)) ];
		LeftTitle->AddSlot().FillWidth(1).Padding(18,0).VAlign(VAlign_Center)[ Label(TEXT("Settings"),34,Cream()) ];
		LeftTitle->AddSlot().AutoWidth().VAlign(VAlign_Center)[ Label(Notice.IsEmpty()?FString(TEXT("Q / E    or    LB / RB     Change page")):Notice,16,Mint) ];
		Body->AddSlot().AutoHeight().Padding(0,0,0,16)[ LeftTitle ];
		Body->AddSlot().AutoHeight()
		[
			SNew(SBox).HeightOverride(550)
			[
				SNew(SHorizontalBox)
				+SHorizontalBox::Slot().AutoWidth().Padding(0,0,24,0)[ SNew(SBox).WidthOverride(284)[ Nav ] ]
				+SHorizontalBox::Slot().FillWidth(1)[ List ]
			]
		];
		for (int32 I=0;I<NumPages;++I)
		{
			Nav->AddSlot().AutoHeight().Padding(0,0,0,6)
			[ SNew(SBox).HeightOverride(60)[ Button(Pages[I],I==Page?Mint:PanelInk,I==Page?Plum:Cream(),Draft[LargeType]?22:20,[this,I]{SelectPage(I);},true) ] ];
		}
		Nav->AddSlot().FillHeight(1);
		Nav->AddSlot().AutoHeight().Padding(4,0,0,6)[ Label(TEXT("MOVE    Arrows / D-pad"),14,Cream()) ];
		Nav->AddSlot().AutoHeight().Padding(4,0,0,8)[ Label(TEXT("APPLY    Enter / X"),14,Cream()) ];
		const float RowHeight=Page==Graphics?42.f:Page==Rendering?48.f:58.f;
		for (int32 I=0;I<Count;++I)
		{
			if (Rows[I].Page!=Page) continue;
			List->AddSlot().AutoHeight().Padding(0,0,0,Page==Graphics?3.f:Page==Rendering?4.f:5.f)
			[ SNew(SBox).HeightOverride(RowHeight)[ OptionRow(I) ] ];
		}
		FString Help=Rows[Selected].Hint;
		if (Page==Display && bPIE && (Selected==Window || Selected==Resolution || Selected==Sync))
			Help=TEXT("Use Standalone Game for window mode, resolution and display refresh tests.");
		if (Page==Rendering && Selected==Upscaler)
			Help=FString::Printf(TEXT("DLSS  %s      /      FSR  %s      /      Hardware RT  %s"),bDLSS?TEXT("available"):TEXT("unavailable"),bFSR?TEXT("available"):TEXT("unavailable"),bRT?TEXT("available"):TEXT("unavailable"));
		Body->AddSlot().AutoHeight().Padding(0,9,0,14)
		[ SNew(SBox).HeightOverride(52)[ Card(PanelInk,Label(Help,15,Cream(),false),FMargin(14,0)) ] ];
		Lower->AddSlot().FillWidth(1).Padding(0,0,8,0)[ Button(TEXT("Back   P / B"),Cream(),Plum,17,[]{Dismiss();}) ];
		Lower->AddSlot().FillWidth(1).Padding(0,0,8,0)[ Button(TEXT("Page defaults   R"),PanelInk,Cream(),17,[this]{ResetPage();}) ];
		Lower->AddSlot().FillWidth(.8f).Padding(0,0,8,0)[ Button(TEXT("Undo all"),PanelInk,Cream(),17,[this]{Draft=Saved;Notice=TEXT("Changes discarded");DrawPage();}) ];
		if (CanPickAPI() && Saved[GraphicsAPI]!=RunningAPI())
			Lower->AddSlot().FillWidth(1.05f).Padding(0,0,8,0)[ Button(TEXT("Restart now"),Mint,Plum,17,[this]{
				if (RelaunchWithAPI(Saved[GraphicsAPI])) FPlatformMisc::RequestExit(true);
				else { Notice=TEXT("Restart failed. Close and start the game again."); DrawPage(); }
			}) ];
		Lower->AddSlot().FillWidth(1.1f)[ Button(TEXT("Apply changes"),Sun,Plum,18,[this]{Commit();}) ];
		Body->AddSlot().AutoHeight()[ SNew(SBox).HeightOverride(59)[ Lower ] ];
	}
};
} // namespace

void Start(AActor* Actor, UCameraComponent* Camera)
{
	if (!Actor || !Actor->GetWorld()->GetGameViewport() || Owner.IsValid()) return;
	Owner=Actor;
	View=Camera;
	Viewport=Actor->GetWorld()->GetGameViewport();
	bPIE=Actor->GetWorld()->WorldType==EWorldType::PIE;
	UGameUserSettings* Pref=System();
#if PLATFORM_WINDOWS
	bDLSS=UDLSSLibrary::IsDLSSSupported();
	bFSR=CVar(FsrOn) && CVar(FsrMode) && GMaxRHIFeatureLevel>=ERHIFeatureLevel::SM6;
#endif
	bRT=GRHISupportsRayTracing && ReadInt(TEXT("r.RayTracing")) && CVar(TEXT("r.RayTracing.Enable"));
	bHDR=!bPIE && Pref->SupportsHDRDisplayOutput();
	Modes.Reset();
	if (!bPIE) UKismetSystemLibrary::GetSupportedFullscreenResolutions(Modes);
	Modes.RemoveAll([](FIntPoint M){return M.X<960 || M.Y<540;});
	Modes.AddUnique(Pref->GetDesktopResolution());
	Modes.AddUnique(Pref->GetScreenResolution());
	Modes.Sort([](FIntPoint A,FIntPoint B){return A.X==B.X ? A.Y<B.Y : A.X<B.X;});
	PreviousQuality=Scalability::GetQualityLevels();
	if (bPIE)
	{
		for (const TCHAR* Name : {FsrOn,FsrMode,DlssOn,Percentage,TEXT("r.RayTracing.Enable"),TEXT("r.Lumen.HardwareRayTracing"),
			TEXT("r.RayTracing.Shadows"),TEXT("r.Tonemapper.Sharpen"),TEXT("r.AntiAliasingMethod"),TEXT("r.TemporalAA.Upscaler"),
			TEXT("r.TemporalAA.Upsampling"),TEXT("r.VSync"),TEXT("t.MaxFPS")})
			if (auto* Var=CVar(Name)) PreviousCVars.Add(Name,Var->GetString());
	}
	for (int32 I=0;I<Count;++I) Defaults[I]=Rows[I].Initial;
	Defaults[Resolution]=Modes.IndexOfByKey(Pref->GetDesktopResolution());
	Defaults[RayTrace]=bRT && ReadInt(TEXT("r.RayTracing.Enable"));
	FProfile P=Defaults;
	P[Window]=int32(Pref->GetFullscreenMode());
	P[Resolution]=Modes.IndexOfByKey(Pref->GetScreenResolution());
	P[Sync]=Pref->IsVSyncEnabled();
	P[HDR]=bHDR && Pref->IsHDREnabled();
	for (int32 I=0;I<int32(UE_ARRAY_COUNT(Caps));++I) if (Caps[I]==Pref->GetFrameRateLimit()) P[FrameCap]=I;
	for (int32 I=Distance;I<=Edges;++I) P[I]=PreviousQuality.*Groups[I-Distance];
	P[Preset]=P[Textures];
	for (int32 I=Sync;I<Count;++I)
	{
		GConfig->GetInt(Section,Rows[I].Key,P[I],GGameUserSettingsIni);
		P[I]=FMath::Clamp(P[I],Rows[I].Min,Rows[I].Max);
	}
	if (!GConfig->DoesSectionExist(Section,GGameUserSettingsIni))
	{
		// First start without saved settings uses Lumen Lite.
		P[RayTrace]=Defaults[RayTrace];
		P[Lighting]=Defaults[Lighting];
		P[Reflections]=Defaults[Reflections];
	}
	P[LumenMode]=ModeFrom(P);
	int32 API=RunningAPI();
	if (!GConfig->GetInt(Section,Rows[GraphicsAPI].Key,API,GGameUserSettingsIni)) API=RunningAPI();
	P[GraphicsAPI]=FMath::Clamp(API,0,1);
	if (!bHDR) P[HDR]=0;
	const int32 Running=RunningAPI();
	UE_LOG(LogTemp,Display,TEXT("VV pause settings: DLSS %d, FSR %d, hardware RT %d, API %s, running %s, PIE %d"),bDLSS,bFSR,bRT,P[GraphicsAPI]==0?TEXT("Vulkan"):TEXT("DirectX 12"),Running==0?TEXT("Vulkan"):Running==1?TEXT("DirectX 12"):TEXT("DirectX 11"),bPIE);
	ApplyProfile(P,false);
}

void End(AActor* Actor)
{
	if (Owner.Get()!=Actor) return;
	Dismiss();
	if (bPIE)
	{
		if (bFSR && ReadInt(FsrOn)) Set(FsrOn,0);
#if PLATFORM_WINDOWS
		if (bDLSS && ReadInt(DlssOn)) UDLSSLibrary::EnableDLSS(false);
#endif
		Scalability::SetQualityLevels(PreviousQuality);
		for (const auto& Pair : PreviousCVars) Set(*Pair.Key,*Pair.Value);
		if (Saved[ColorFilter]) UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(static_cast<EColorVisionDeficiency>(0),0.f,false,false);
	}
	if (FAudioDeviceHandle Device=Actor->GetWorld()->GetAudioDevice()) Device->SetTransientPrimaryVolume(1.f);
	if (bPushedMix)
	{
		if (auto* Mix=FindObject<USoundMix>(nullptr,TEXT("/Game/ViceVersa/Audio/SMix_VV.SMix_VV")))
			UGameplayStatics::PopSoundMixModifier(Actor->GetWorld(),Mix);
	}
	PreviousCVars.Reset();
	bPushedMix=false;
	Viewport.Reset();
	Owner.Reset();
	View.Reset();
}

void Show(APlayerController* PC,UUserWidget* PauseMenu)
{
	if (!PC || !PauseMenu || Panel.IsValid() || !Viewport.IsValid()) return;
	ParentMenu=PauseMenu;
	Panel=SNew(SGameOptions);
	PauseMenu->SetVisibility(ESlateVisibility::Collapsed);
	Viewport->AddViewportWidgetContent(Panel.ToSharedRef(),200);
	FSlateApplication::Get().SetAllUserFocus(Panel,EFocusCause::SetDirectly);
	UE_LOG(LogTemp,Display,TEXT("VV settings opened from WBP_PauseMenu.RowSettings"));
}

bool Dismiss()
{
	if (!Panel.IsValid()) return false;
	Panel->CancelPreview();
	if (Viewport.IsValid()) Viewport->RemoveViewportWidgetContent(Panel.ToSharedRef());
	if (ParentMenu.IsValid())
	{
		ParentMenu->SetVisibility(ESlateVisibility::Visible);
		if (FSlateApplication::IsInitialized()) FSlateApplication::Get().SetAllUserFocus(ParentMenu->TakeWidget(),EFocusCause::SetDirectly);
	}
	Panel.Reset();
	ParentMenu.Reset();
	return true;
}

int32 RunningAPI()
{
	const FString Name = GDynamicRHI ? FString(GDynamicRHI->GetName()) : FString();
	return Name.Contains(TEXT("Vulkan")) ? 0 : (Name.Contains(TEXT("D3D12")) ? 1 : 2);
}

bool HasExplicitAPI()
{
	TArray<FString> Tokens;
	ParseArgs(FCommandLine::Get(), Tokens);
	for (const FString& Arg : Tokens) if (IsAPIFlag(Arg)) return true;
	return false;
}

bool RelaunchWithAPI(int32 API)
{
	const FString Args = RestartArgs(API);
	UE_LOG(LogTemp, Display, TEXT("VV graphics API: restarting with %s"), *Args);
	FProcHandle Proc = FPlatformProcess::CreateProc(FPlatformProcess::ExecutablePath(), *Args, true, false, false, nullptr, 0, nullptr, nullptr, nullptr);
	if (!Proc.IsValid()) return false;
	FPlatformProcess::CloseProc(Proc);
	return true;
}

float LookScale(bool bPitch)
{
	return Saved[Sensitivity]*.01f*(bPitch && Saved[InvertY] ? -1.f:1.f);
}

void StickLook(APlayerController* PC,float DeltaSeconds)
{
	if (!PC) return;
	const FVector2D Stick(PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX),PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY));
	const double Length=Stick.Size(), Inner=Saved[DeadZone]*.01;
	if (Length<=Inner) return;
	const FVector2D Aim=Stick/Length*((FMath::Min(Length,1.)-Inner)/(1.-Inner))*DeltaSeconds*Saved[PadSpeed];
	PC->AddYawInput(float(Aim.X));
	PC->AddPitchInput(float(Aim.Y)*(Saved[PadInvert] ? 1.f:-1.f));
}

bool PauseBlur() { return Saved[BlurMenu]!=0; }
} // namespace VVOptions

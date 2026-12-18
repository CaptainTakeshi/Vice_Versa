#include "ViceVersaDayNightCycle.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
	// The legacy actor keeps its components for existing levels. The dome now
	// draws both celestial cutouts from directions without world-space parallax.
	constexpr int32 SunBandCount = 5;
	constexpr float SunDiscRadius = 1150.f, SunBandHeight = 62.f, SunBandSpacing = 175.f;
	constexpr float SunRiseHour = 6.50f;
	constexpr float SunSetHour = 19.75f;
	constexpr float ShadowLift = 25.0f;
	const TCHAR* ShadowDayMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Shadow");
	const TCHAR* ShadowNightMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_ShadowNight");

	FLinearColor PaperRGB(uint32 Color)
	{
		return FLinearColor(((Color>>16)&255)/255.f,((Color>>8)&255)/255.f,(Color&255)/255.f);
	}

	// The paper shadows are hard offset slabs, so the loop swings them away from
	// the sun and makes them longer as it drops. Each slab's authored scale is its
	// footprint on the ground, and it is kept the first time the slab is seen.
	void UpdateShadows(UWorld* World, const FVector& SunLocation, bool bDay)
	{
		if (!World)
		{
			return;
		}

		// The run of each slab in cm is a component tag, written once by
		// Content/Python/viceversa_shadows.py, so it survives a reload. The width
		// and thickness are never written and stay as authored.

		// A slab without the tag must keep the scale it had the first time it was
		// seen. Reading its current scale on every refresh fed the written length
		// back into the next read, so an untagged slab grew by up to 3.2x per
		// refresh, worst at night, until the matrix went non-invertible.
		static TMap<TWeakObjectPtr<USceneComponent>, float> AuthoredRuns;

		// The two materials are shared by every shadow slab. A strong pointer
		// keeps the LoadMap GC from collecting them between map loads.
		static TStrongObjectPtr<UMaterialInterface> DayShadow;
		static TStrongObjectPtr<UMaterialInterface> NightShadow;
		if (!DayShadow.IsValid())
		{
			DayShadow.Reset(LoadObject<UMaterialInterface>(nullptr, ShadowDayMaterial));
		}
		if (!NightShadow.IsValid())
		{
			NightShadow.Reset(LoadObject<UMaterialInterface>(nullptr, ShadowNightMaterial));
		}

		for (TActorIterator<AActor> ActorIt(World); ActorIt; ++ActorIt)
		{
			AActor* Owner = *ActorIt;
			if (!Owner)
			{
				continue;
			}

			const FVector Origin = Owner->GetActorLocation();
			const FVector ToSun = SunLocation - Origin;
			const float Elevation = FMath::Atan2(FMath::Max(ToSun.Z, 1.0f), FMath::Max(ToSun.Size2D(), 1.0f));
			// A hard cap of 3.2, and an 8 degree floor on the elevation it worked
			// out, held the shadow at one length for the last two hours of the day.
			// The floor is 2.5 degrees now, so the raw stretch keeps rising, and
			// the cap below creeps up to 3.7 as the sun drops.
			const float RawStretch = 1.0f / FMath::Tan(
				FMath::Max(Elevation, FMath::DegreesToRadians(2.5f)));
			const float Stretch = FMath::Clamp(RawStretch, 0.9f,
				3.2f + 0.5f * FMath::Clamp((RawStretch - 3.2f) / 25.0f, 0.0f, 1.0f));

			FVector Away(-ToSun.X, -ToSun.Y, 0.0f);
			Away = Away.GetSafeNormal();
			if (Away.IsNearlyZero())
			{
				Away = FVector(1.0f, 0.0f, 0.0f);
			}
			const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Away.Y, Away.X));

			for (UActorComponent* Component : Owner->GetComponents())
			{
				USceneComponent* Slab = Cast<USceneComponent>(Component);
				if (!Slab || !Slab->GetFName().ToString().EndsWith(TEXT("Shadow")))
				{
					continue;
				}

				float Run = 0.0f;
				for (const FName& Tag : Slab->ComponentTags)
				{
					const FString Text = Tag.ToString();
					if (Text.StartsWith(TEXT("ShadowRun="))) 
					{
						Run = FCString::Atof(*Text.RightChop(10));
					}
				}

				const bool bHouseShadow = Slab->GetFName() == TEXT("HouseShadow");
				const bool bMoonShadow = bHouseShadow && !bDay;

				const FVector Current = Slab->GetRelativeScale3D();
				if (Run <= 0.0f)
				{
					float* Cached = AuthoredRuns.Find(Slab);
					if (!Cached)
					{
						if (AuthoredRuns.Num() > 64)
						{
							AuthoredRuns.Reset();
						}
						Cached = &AuthoredRuns.Add(Slab, Current.X * 100.0f);
					}
					Run = *Cached;
				}
				Run = FMath::Clamp(Run, 10.0f, 5000.0f);

				// The slab counts as a 100 cm cube, and it is put on its middle so
				// that it starts at the base of the object. The lift keeps the thin
				// slab out of the sloped sand.
				const float Length = Run * Stretch;
				Slab->SetMobility(EComponentMobility::Movable);
				Slab->SetRelativeLocationAndRotation(Away * (Length * 0.5f) + FVector(0.0f, 0.0f, ShadowLift),
					FRotator(0.0f, Yaw, 0.0f));
				Slab->SetRelativeScale3D(FVector(Length / 100.0f, Current.Y, Current.Z));
				Slab->SetVisibility(bDay || bMoonShadow);
				if (bHouseShadow && DayShadow.IsValid() && NightShadow.IsValid())
				{
					if (UStaticMeshComponent* HouseSlab = Cast<UStaticMeshComponent>(Slab))
					{
						// A slab can be pending kill while the next map loads.
						if (IsValid(HouseSlab))
						{
							HouseSlab->SetMaterial(0, bMoonShadow ? NightShadow.Get() : DayShadow.Get());
						}
					}
				}
			}
		}
	}

	// The beach is in Florida, so the weather follows the wet season there: the
	// morning is clear, a cell builds over the sea after midday, it breaks between
	// 14:00 and 16:30 with heavy rain and lightning, and the evening clears. About
	// three afternoons in ten stay dry, which is what a real week looks like.
	struct FVVWeather
	{
		float Storm = 0.0f;
		float Rain = 0.0f;
	};

	FVVWeather SampleWeather(const UWorld* World, float Hour)
	{
		FVVWeather Out;

		constexpr float StormStart = 12.5f;
		constexpr float PeakStart = 14.0f;
		constexpr float PeakEnd = 16.5f;
		// The cell clears before golden hour.
		constexpr float StormEnd = 18.0f;

		float Window = 0.0f;
		if (Hour > StormStart && Hour < PeakStart)
		{
			Window = (Hour - StormStart) / (PeakStart - StormStart);
		}
		else if (Hour >= PeakStart && Hour <= PeakEnd)
		{
			Window = 1.0f;
		}
		else if (Hour > PeakEnd && Hour < StormEnd)
		{
			Window = 1.0f - (Hour - PeakEnd) / (StormEnd - PeakEnd);
		}

		if (Window <= 0.0f)
		{
			return Out;
		}

		// A slow swell decides how hard this afternoon hits, so the loop shows both
		// the dry afternoons and the pounding ones, and it needs no saved state.
		const float Seconds = World ? static_cast<float>(World->GetTimeSeconds()) : 0.0f;
		const float Swell = 0.5f + 0.5f * FMath::Sin(Seconds * 2.0f * PI / 420.0f);
		const float Gate = FMath::Clamp((Swell - 0.18f) / 0.28f, 0.0f, 1.0f);
		const float Strength = Window * Gate * FMath::Lerp(0.45f, 1.0f, Swell);

		Out.Storm = FMath::Clamp(Strength, 0.0f, 1.0f);
		Out.Rain = FMath::Clamp((Out.Storm - 0.12f) / 0.88f, 0.0f, 1.0f);
		return Out;
	}

	// A storm cell pulls the whole palette toward wet slate: the sky loses its warm
	// colour, the sun goes pale behind the cloud, and every paper surface cools.
	void DarkenKey(FVVTimeKey& Key, float Storm)
	{
		if (Storm <= 0.0f)
		{
			return;
		}

		const FLinearColor StormTop(0.21f, 0.23f, 0.33f);
		const FLinearColor StormBottom(0.50f, 0.52f, 0.60f);
		// At the height of the cell the sun is cloud, not sun: it drops almost to the
		// sky, so the disc and its stripes read as a pale patch behind the rain.
		const FLinearColor StormSun(0.58f, 0.57f, 0.66f);
		const FLinearColor StormTint(0.74f, 0.74f, 0.86f);
		const float Amount = Storm * 0.85f;

		Key.SkyTop = FMath::Lerp(Key.SkyTop, StormTop, Amount);
		Key.SkyBottom = FMath::Lerp(Key.SkyBottom, StormBottom, Amount);
		Key.Sun = FMath::Lerp(Key.Sun, StormSun, Amount);
		Key.SunBand = FMath::Lerp(Key.SunBand, StormBottom, Amount);
		Key.Tint = FMath::Lerp(Key.Tint, StormTint, Amount * 0.6f);
	}

	// The drops and the bolts are level actors tagged by Content/Python/
	// viceversa_weather.py. The rain material also fades with RainAmount, but the
	// actors are switched too, so nothing renders in a dry sky.
	void PlaceWeather(UWorld* World, const FVVWeather& Weather)
	{
		if (!World)
		{
			return;
		}

		const bool bRaining = Weather.Rain > 0.02f;
		const float Seconds = static_cast<float>(World->GetTimeSeconds());

		// One short strike every 2.7 s at the height of the cell. The window is wide
		// enough that a 10 Hz refresh always lands inside it, and a strike is a
		// flash, not a light, so no actor has to tick.
		constexpr float StrikePeriod = 2.7f;
		const float Slot = FMath::Frac(Seconds / StrikePeriod);
		const int32 Strike = FMath::FloorToInt(Seconds / StrikePeriod);
		const bool bStrike = Weather.Storm > 0.45f && Slot < 0.09f;
		const int32 StrikeBolt = Strike % 3;

		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* Actor = *It;
			if (!Actor)
			{
				continue;
			}

			const bool bDrop = Actor->ActorHasTag(TEXT("ViceVersaRain"));
			const bool bBolt = Actor->ActorHasTag(TEXT("ViceVersaBolt"));
			if (!bDrop && !bBolt)
			{
				continue;
			}

			bool bShow = bDrop ? bRaining : false;
			if (bBolt && bStrike)
			{
				int32 Index = -1;
				for (const FName& Tag : Actor->Tags)
				{
					const FString Text = Tag.ToString();
					if (Text.StartsWith(TEXT("BoltIndex")))
					{
						Index = FCString::Atoi(*Text.RightChop(9));
					}
				}
				bShow = Index == StrikeBolt;
			}

			if (USceneComponent* Root = Actor->GetRootComponent())
			{
				Root->SetVisibility(bShow, true);
			}
		}
	}

	// Stars are switched on by the palette, not by a light. This one scalar is
	// written into the collection, and M_VV_Star fades its opacity with it, so
	// the whole field comes up and goes out with no per-actor code.
	float NightAmountForHour(float Hour)
	{
		return 1.f - FMath::SmoothStep(4.8f,6.68f,Hour)
			+ FMath::SmoothStep(19.04f,20.95f,Hour);
	}

	FVVTimeKey BlendKeys(const FVVTimeKey& A, const FVVTimeKey& B, float Alpha)
	{
		FVVTimeKey Out;
		Out.Hour = FMath::Lerp(A.Hour, B.Hour, Alpha);
		Out.SkyTop = FMath::Lerp(A.SkyTop, B.SkyTop, Alpha);
		Out.SkyBottom = FMath::Lerp(A.SkyBottom, B.SkyBottom, Alpha);
		Out.Sun = FMath::Lerp(A.Sun, B.Sun, Alpha);
		Out.SunBand = FMath::Lerp(A.SunBand, B.SunBand, Alpha);
		Out.Tint = FMath::Lerp(A.Tint, B.Tint, Alpha);
		return Out;
	}
}

AViceVersaDayNightCycle::AViceVersaDayNightCycle()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SunPivot = CreateDefaultSubobject<USceneComponent>(TEXT("SunPivot"));
	SunPivot->SetupAttachment(Root);
	SunPivot->SetRelativeRotation(FRotator(0.0f, 90.0f, 0.0f));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> DiscFinder(
		TEXT("/Game/ViceVersa/Materials/M_VV_SunDisc.M_VV_SunDisc"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BandFinder(
		TEXT("/Game/ViceVersa/Materials/M_VV_SunBand.M_VV_SunBand"));

	SunDisc = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SunDisc"));
	SunDisc->SetupAttachment(SunPivot);
	SunDisc->SetStaticMesh(CylinderFinder.Object);
	// Pitch 90 lays the cylinder's axis on the pivot's forward axis, so the
	// circular face is the picture plane and the thickness points away.
	SunDisc->SetRelativeRotation(FRotator(90.0f, 0.0f, 0.0f));
	SunDisc->SetRelativeScale3D(FVector(SunDiscRadius / 50.0f, SunDiscRadius / 50.0f, 0.06f));
	SunDisc->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SunDisc->SetCollisionProfileName(TEXT("NoCollision"));
	SunDisc->SetCastShadow(false);
	if (DiscFinder.Object)
	{
		SunDisc->SetMaterial(0, DiscFinder.Object);
	}

	for (int32 Index = 0; Index < SunBandCount; ++Index)
	{
		const float BandZ = (Index - (SunBandCount - 1) * 0.5f) * SunBandSpacing;
		// Width from the disc chord at the band's outer edge, so a stripe never
		// sticks out past the circle.
		const float Half = FMath::Sqrt(FMath::Max(
			FMath::Square(SunDiscRadius) - FMath::Square(FMath::Abs(BandZ) + SunBandHeight * 0.5f), 1.0f));
		const float BandWidth = 2.0f * Half;

		UStaticMeshComponent* Band = CreateDefaultSubobject<UStaticMeshComponent>(
			*FString::Printf(TEXT("SunBand%d"), Index));
		Band->SetupAttachment(SunPivot);
		Band->SetStaticMesh(CubeFinder.Object);
		// Local -X is the side the camera looks from, so the stripes sit 8 cm
		// proud of the disc face and never fight with it.
		Band->SetRelativeLocation(FVector(-8.0f, 0.0f, BandZ));
		Band->SetRelativeScale3D(FVector(0.04f, BandWidth / 100.0f, SunBandHeight / 100.0f));
		Band->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Band->SetCollisionProfileName(TEXT("NoCollision"));
		Band->SetCastShadow(false);
		if (BandFinder.Object)
		{
			Band->SetMaterial(0, BandFinder.Object);
		}
		SunBands.Add(Band);
	}
}

void AViceVersaDayNightCycle::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);

	EnsureKeys();
	if (!Collection)
	{
		Collection = LoadObject<UMaterialParameterCollection>(nullptr, *CollectionPath);
	}
	ApplyTimeOfDay(TimeOfDay);

#if WITH_EDITOR
	// In the editor, hide the parked sky dome (TB_Sky). From outside it shows as a tan
	// ball over Tampa, and its sky material makes the editor print a "skydome does not
	// cover that part of the screen" warning. The game ignores bHiddenEd, and
	// UpdateSkyFollow snaps the dome onto the player at runtime.
	if (UWorld* EditorWorld = GetWorld())
	{
		if (!EditorWorld->IsGameWorld())
		{
			for (TActorIterator<AActor> It(EditorWorld); It; ++It)
			{
				if (It->ActorHasTag(TEXT("ViceVersaSky")))
				{
					It->bHiddenEd = true;
				}
			}
		}
	}
#endif
}

void AViceVersaDayNightCycle::BeginPlay()
{
	Super::BeginPlay();

	EnsureKeys();
	if (!Collection)
	{
		Collection = LoadObject<UMaterialParameterCollection>(nullptr, *CollectionPath);
	}
	ApplyTimeOfDay(TimeOfDay);

	UE_LOG(LogTemp, Display, TEXT("ViceVersa cycle: start at hour %.2f, collection %s"),
		TimeOfDay, Collection ? TEXT("loaded") : TEXT("missing"));
}

void AViceVersaDayNightCycle::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UWorld* World = GetWorld();
	if (World && World->IsGameWorld())
	{
		UpdateSkyFollow();
	}

	if (!bAnimate || CycleSeconds <= 1.0f)
	{
		return;
	}

	TimeOfDay = FMath::Fmod(TimeOfDay + DeltaSeconds * 24.0f / CycleSeconds, 24.0f);

	// Ten colour writes a second is enough and keeps the parameter collection
	// update off every frame.
	RefreshAccumulator += DeltaSeconds;
	if (RefreshAccumulator >= 0.1f)
	{
		RefreshAccumulator = 0.0f;
		ApplyTimeOfDay(TimeOfDay);
	}
}

void AViceVersaDayNightCycle::SetTimeOfDay(float Hour)
{
	ApplyTimeOfDay(Hour);
}

void AViceVersaDayNightCycle::EnsureKeys()
{
	if (Keys.Num() > 0)
	{
		return;
	}

	auto Add = [this](float Hour, const FLinearColor& Top, const FLinearColor& Bottom,
		const FLinearColor& Sun, const FLinearColor& Band, const FLinearColor& Tint)
	{
		FVVTimeKey Key;
		Key.Hour = Hour;
		Key.SkyTop = Top;
		Key.SkyBottom = Bottom;
		Key.Sun = Sun;
		Key.SunBand = Band;
		Key.Tint = Tint;
		Keys.Add(Key);
	};

	// Sky, horizon, sun, middle paper layer and ambient paper tint.
	Add(0.00f, PaperRGB(0x101832), PaperRGB(0x334978), PaperRGB(0xffedb4), PaperRGB(0x273655), PaperRGB(0x595c87));
	Add(4.60f, PaperRGB(0x121932), PaperRGB(0x384775), PaperRGB(0xffedb4), PaperRGB(0x263659), PaperRGB(0x565c88));
	Add(5.50f, PaperRGB(0x253263), PaperRGB(0xe68e83), PaperRGB(0xffedd1), PaperRGB(0x84588a), PaperRGB(0x8c80a0));
	Add(6.15f, PaperRGB(0x6476aa), PaperRGB(0xffb350), PaperRGB(0xfff1ab), PaperRGB(0xf48872), PaperRGB(0xbc9e9e));
	Add(6.70f, PaperRGB(0x6c9aca), PaperRGB(0xffd394), PaperRGB(0xfff0a4), PaperRGB(0xffa88b), PaperRGB(0xf0c4aa));
	Add(7.60f, PaperRGB(0x58abdc), PaperRGB(0xffebc2), PaperRGB(0xfff3a2), PaperRGB(0xafd6df), PaperRGB(0xffe7c9));
	Add(9.00f, PaperRGB(0x47a3db), PaperRGB(0xc0e9ef), PaperRGB(0xfff097), PaperRGB(0x83c9ec), PaperRGB(0xfffbf4));
	Add(12.00f, PaperRGB(0x459dd9), PaperRGB(0xc2ebf1), PaperRGB(0xffeb79), PaperRGB(0x75cee6), PaperRGB(0xffffff));
	Add(16.00f, PaperRGB(0x419bce), PaperRGB(0xbee5e7), PaperRGB(0xffed86), PaperRGB(0x7cd0f0), PaperRGB(0xfffbed));
	Add(17.40f, PaperRGB(0x5c99c5), PaperRGB(0xffda8d), PaperRGB(0xffed81), PaperRGB(0xffaf73), PaperRGB(0xffecc9));
	Add(18.10f, PaperRGB(0x687eb9), PaperRGB(0xffb949), PaperRGB(0xfff098), PaperRGB(0xff9162), PaperRGB(0xffdab5));
	Add(18.60f, PaperRGB(0x626bb1), PaperRGB(0xffb038), PaperRGB(0xfff295), PaperRGB(0xfb7766), PaperRGB(0xffcca1));
	Add(19.25f, PaperRGB(0x514e98), PaperRGB(0xff8b37), PaperRGB(0xffdf79), PaperRGB(0xe06475), PaperRGB(0xebad98));
	Add(19.75f, PaperRGB(0x343d77), PaperRGB(0xfb6941), PaperRGB(0xffd375), PaperRGB(0xb9517c), PaperRGB(0xb08c97));
	Add(20.25f, PaperRGB(0x242a59), PaperRGB(0xad5271), PaperRGB(0xffc878), PaperRGB(0x694786), PaperRGB(0x83799d));
	Add(21.00f, PaperRGB(0x151c40), PaperRGB(0x525584), PaperRGB(0xfff0c1), PaperRGB(0x35396b), PaperRGB(0x66648d));
	Add(22.60f, PaperRGB(0x111b38), PaperRGB(0x3d507c), PaperRGB(0xffedb4), PaperRGB(0x273655), PaperRGB(0x5d6086));
}

FVVTimeKey AViceVersaDayNightCycle::SampleKey(float Hour) const
{
	if (Keys.Num() == 0)
	{
		return FVVTimeKey();
	}
	if (Keys.Num() == 1)
	{
		return Keys[0];
	}

	int32 IndexA = Keys.Num() - 1;
	for (int32 Index = 0; Index < Keys.Num(); ++Index)
	{
		if (Keys[Index].Hour <= Hour)
		{
			IndexA = Index;
		}
		else
		{
			break;
		}
	}
	const int32 IndexB = (IndexA + 1) % Keys.Num();

	float Span = Keys[IndexB].Hour - Keys[IndexA].Hour;
	if (Span <= 0.0f)
	{
		Span += 24.0f;
	}
	float Into = Hour - Keys[IndexA].Hour;
	if (Into < 0.0f)
	{
		Into += 24.0f;
	}

	return BlendKeys(Keys[IndexA], Keys[IndexB], FMath::SmoothStep(0.f, Span, Into));
}

void AViceVersaDayNightCycle::ApplyTimeOfDay(float Hour)
{
	TimeOfDay = FMath::Fmod(FMath::Max(Hour, 0.0f), 24.0f);
	EnsureKeys();

	UWorld* World = GetWorld();
	FVVTimeKey Key = SampleKey(TimeOfDay);
	const FVVWeather Weather = SampleWeather(World, TimeOfDay);
	DarkenKey(Key, Weather.Storm);
	WriteCollection(Key);

	if (World && Collection)
	{
		if (UMaterialParameterCollectionInstance* Parameters = World->GetParameterCollectionInstance(Collection))
		{
			Parameters->SetScalarParameterValue(TEXT("StormAmount"), Weather.Storm);
			Parameters->SetScalarParameterValue(TEXT("RainAmount"), Weather.Rain);
		}
	}

	PlaceSun(TimeOfDay);
	PlaceWeather(World, Weather);

	if (SunPivot)
	{
		const FVector SunLocation = SunPivot->GetComponentLocation();
		UpdateShadows(World, SunLocation, TimeOfDay >= SunRiseHour && TimeOfDay < SunSetHour);
	}
}

void AViceVersaDayNightCycle::WriteCollection(const FVVTimeKey& Key)
{
	UWorld* World = GetWorld();
	if (!World || !Collection)
	{
		return;
	}

	UMaterialParameterCollectionInstance* Instance = World->GetParameterCollectionInstance(Collection);
	if (!Instance)
	{
		return;
	}

	Instance->SetVectorParameterValue(TEXT("Tint"), Key.Tint);
	Instance->SetVectorParameterValue(TEXT("SkyTopColor"), Key.SkyTop);
	Instance->SetVectorParameterValue(TEXT("SkyBottomColor"), Key.SkyBottom);
	Instance->SetVectorParameterValue(TEXT("SunColor"), Key.Sun);
	Instance->SetVectorParameterValue(TEXT("SunBandColor"), Key.SunBand);
	Instance->SetScalarParameterValue(TEXT("NightAmount"), NightAmountForHour(TimeOfDay));
}

void AViceVersaDayNightCycle::PlaceSun(float Hour)
{
	// The sun rises to the east of the Keys. The moon crosses the night sky
	// on its own lower arc. Allow both to cross the horizon continuously.
	const auto Arc=[](float Progress,float Yaw,float Altitude)
	{
		const float Phase=FMath::Clamp(Progress,-.15f,1.15f);
		return FRotator(Altitude*FMath::Sin(Phase*PI),Yaw+180.f*Phase,0.).Vector();
	};
	const FVector Sun=Arc((Hour-SunRiseHour)/(SunSetHour-SunRiseHour),-103.f,55.f);
	const FVector Moon=Arc(((Hour<12.f ? Hour+24.f : Hour)-19.12f)/11.98f,-108.f,42.f);
	const bool Day=Hour>=SunRiseHour && Hour<SunSetHour;
	if (SunPivot)
	{
		SunPivot->SetVisibility(false,true);
		// The day-night root follows the player, so the sun and moon stay
		// relative to the player instead of the world origin.
		SunPivot->SetRelativeLocation((Day ? Sun : Moon)*10000000.);
	}

	UWorld* World=GetWorld();
	if (!World) return;
	static TWeakObjectPtr<UMaterialParameterCollection> Sky;
	if (!Sky.IsValid()) Sky=LoadObject<UMaterialParameterCollection>(nullptr,
		TEXT("/Game/ViceVersa/Materials/Sky/MPC_PaperSky.MPC_PaperSky"));
	if (!Sky.IsValid()) return;
	auto* Params=World->GetParameterCollectionInstance(Sky.Get());
	if (!Params) return;
	const float Dusk=FMath::SmoothStep(16.6f,18.55f,Hour)*(1.f-FMath::SmoothStep(19.76f,21.2f,Hour));
	const float Dawn=FMath::SmoothStep(4.7f,6.15f,Hour)*(1.f-FMath::SmoothStep(6.7f,8.5f,Hour));
	const float Wind=World->IsGameWorld() ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
	Params->SetVectorParameterValue(TEXT("SunDir"),FLinearColor(Sun.X,Sun.Y,Sun.Z,1.f));
	Params->SetVectorParameterValue(TEXT("MoonDir"),FLinearColor(Moon.X,Moon.Y,Moon.Z,1.f));
	Params->SetVectorParameterValue(TEXT("Air"),FLinearColor(Wind,Dusk,Dawn,1.f));
}

void AViceVersaDayNightCycle::UpdateSkyFollow()
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || !Root)
	{
		return;
	}

	APlayerController* PC = World->GetFirstPlayerController();
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		return;
	}

	if (!bSkyFollowReady)
	{
		bSkyFollowReady = true;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* Actor = *It;
			if (!Actor || Actor == this)
			{
				continue;
			}

			// PIE and packaged levels give actors generic runtime names (StaticMeshActor_0),
			// so the visible sky dome (TB_Sky, 75 km) and the other sky actors are matched
			// by their level tags. The hidden legacy sphere (VV_Sky) is not tagged.
			const bool bSkyActor = Actor->ActorHasTag(TEXT("ViceVersaSky"))
				|| Actor->ActorHasTag(TEXT("ViceVersaStars"))
				|| Actor->ActorHasTag(TEXT("ViceVersaClouds"))
				|| Actor->ActorHasTag(TEXT("ViceVersaRain"))
				|| Actor->ActorHasTag(TEXT("ViceVersaBolt"))
				|| Actor->ActorHasTag(TEXT("ViceVersaFlare"))
				|| Actor->ActorHasTag(TEXT("ViceVersaSunRay"));
			if (!bSkyActor)
			{
				continue;
			}

			USceneComponent* ActorRoot = Actor->GetRootComponent();
			if (!ActorRoot || ActorRoot->GetAttachParent() == Root)
			{
				continue;
			}

			ActorRoot->SetMobility(EComponentMobility::Movable);
			ActorRoot->AttachToComponent(Root, FAttachmentTransformRules::KeepWorldTransform);
			if (Actor->ActorHasTag(TEXT("ViceVersaSky")))
			{
				// The sky dome is parked far below the map in the editor so it does not
				// hide the extended world from above; snap it onto the player here.
				ActorRoot->SetRelativeLocation(FVector::ZeroVector);
			}
		}
		UE_LOG(LogTemp, Display, TEXT("ViceVersa sky follow: attached sky, stars, clouds and weather to the day-night root"));
	}

	const FVector PlayerLocation = Pawn->GetActorLocation();
	Root->SetWorldLocation(FVector(PlayerLocation.X, PlayerLocation.Y, 0.0f));
}

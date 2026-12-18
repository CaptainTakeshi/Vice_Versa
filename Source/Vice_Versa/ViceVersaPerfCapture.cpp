// Lightweight Shipping-safe capture hook for repeatable ground-level performance checks.
// It is inert unless the process is launched with -VVPerfCapture=<dir> (19 teleport poses)
// or -VVPerfCross=<dir> (walk across the FL_32_23 / FL_31_23 state chunk border).

#include "CoreMinimal.h"
#include "Tickable.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Misc/DateTime.h"
#include "Misc/EngineVersion.h"
#include "HAL/PlatformTime.h"
#include "HAL/PlatformMisc.h"
#include "HAL/IConsoleManager.h"
#include "HAL/FileManager.h"
#include "UnrealClient.h"
#include "ViceVersaDayNightCycle.h"

namespace
{
	struct FVVPerfPoseDef
	{
		const TCHAR* Name;
		FVector Location;
		float Pitch;
		float Yaw;
	};

	// World layout (2026-12-17): the state stands upright, north = -Y, its flat north border on the
	// ocean plane's north edge. World X = state x * 100 + 8134827, world Y = -state y * 100 - 4825420.
	const FVVPerfPoseDef GPerfPoseDefs[] =
	{
		{ TEXT("airport"), FVector(8107915.9, -4816780.6, 1090.0), -5.0f, 340.0f },
		{ TEXT("city1"),   FVector(11195851.2, -4275843.9, 90.0),  -2.0f, 270.0f },
		{ TEXT("city2"),   FVector(6203394.5, -3744382.4, 90.0), -2.0f, 0.0f },
		{ TEXT("city3"),   FVector(7193626.9, -3244033.7, 90.0),  -2.0f, 270.0f },
		// Streamed state chunk FL_31_23 (Orlando): loaded at runtime by AViceVersaChunkStreamer.
		{ TEXT("orlando"), FVector(19499826.9, -11013419.6, 120.0), 0.0f, 0.0f },
		{ TEXT("tampa"),   FVector(8883627.8, -4464967.1, 90.0), -2.0f, 270.0f },
		{ TEXT("seam"),    FVector(9952061.7, -1500569.5, 90.0), -2.0f, 270.0f },
		{ TEXT("sarasota"), FVector(8174289.9, 2307157.6, 90.0), -2.0f, 270.0f },
		{ TEXT("fortmyers"), FVector(14651793.8, 10017915.8, 90.0), -2.0f, 270.0f },
		{ TEXT("naples"),  FVector(15414258.1, 15540006.7, 90.0), -2.0f, 270.0f },
		{ TEXT("alligator"), FVector(24217524.2, 15454676.3, 90.0), -2.0f, 270.0f },
		{ TEXT("okeechobee"), FVector(24020759.2, 9359653.3, 90.0), -2.0f, 270.0f },
		{ TEXT("everglades"), FVector(25541012.1, 19809847.2, 90.0), -2.0f, 270.0f },
		{ TEXT("ftlauderdale"), FVector(31721157.5, 15760535.7, 90.0), -2.0f, 270.0f },
		{ TEXT("mia"),     FVector(30414766.1, 19413103.0, 90.0), -2.0f, 0.0f },
		{ TEXT("miami"),   FVector(31184972.9, 19757762.5, 90.0), -2.0f, 270.0f },
		{ TEXT("miamibeach"), FVector(31753623.7, 19532800.8, 90.0), -2.0f, 270.0f },
		{ TEXT("keybiscayne"), FVector(31461015.4, 20519201.9, 90.0), -2.0f, 270.0f },
		// 800 km straight down over the state grid centre, camera yaw 270: north up, the whole state
		// upright with its flat north border on the top edge of the ocean square (overview layer).
		{ TEXT("overview"), FVector(-4865173.0, -1605420.0, 80000000.0), -89.0f, 270.0f },
	};

	// Border crossing run (-VVPerfCross=<dir>): the pawn moves along a straight road (local
	// y = 55478.2 m) from streamed chunk FL_32_23 into FL_31_23 across the state border at
	// local x = 120000 m, at Unreal's default character speed 600 cm/s. It is never a
	// teleport during the walk: every frame moves the pawn 10 cm further along the road.
	// Walking west loads the dense column FL_30_22/23/24 (182,624 instances) at the border:
	// the heavy case for the streamer.
	const double GCrossSpeedCmPerSec = 600.0;
	const double GCrossStartLocalX = 120030.0;
	const double GCrossBorderLocalX = 120000.0;
	const double GCrossEndLocalX = 119940.0;
	const double GCrossBorderDistCm = (GCrossStartLocalX - GCrossBorderLocalX) * 100.0;
	const double GCrossWalkSeconds = (GCrossStartLocalX - GCrossEndLocalX) * 100.0 / GCrossSpeedCmPerSec;
	const double GCrossAfterSeconds = GCrossBorderDistCm / GCrossSpeedCmPerSec + 3.0;
	const FVector GCrossStart(20137827.0, -10373240.0, 120.0);
	const FVector GCrossDir(-1.0, 0.0, 0.0);

	FString VVPerfCvarsText()
	{
		FString Text = TEXT("[cvars]\n");
		const TCHAR* CVarNames[] = {
			TEXT("r.ScreenPercentage"), TEXT("r.AntiAliasingMethod"), TEXT("r.TemporalAA.Upscaler"),
			TEXT("r.TemporalAA.Upsampling"), TEXT("r.DynamicRes.OperationMode"), TEXT("r.NGX.DLSS.Enable"),
			TEXT("r.FidelityFX.FSR.Enabled"), TEXT("r.RayTracing.Enable"), TEXT("r.Lumen.HardwareRayTracing"),
			TEXT("r.RayTracing.Shadows"), TEXT("r.Tonemapper.Sharpen"), TEXT("r.VSync"), TEXT("t.MaxFPS"),
			TEXT("sg.ResolutionQuality"), TEXT("sg.AntiAliasingQuality"), TEXT("sg.ShadowQuality"),
			TEXT("sg.GlobalIlluminationQuality"), TEXT("sg.ReflectionQuality"), TEXT("sg.PostProcessQuality"),
			TEXT("sg.EffectsQuality"), TEXT("sg.ViewDistanceQuality"), TEXT("sg.TextureQuality"),
			TEXT("sg.FoliageQuality"), TEXT("sg.ShadingQuality"), TEXT("sg.LandscapeQuality"),
			TEXT("r.Lumen.DiffuseIndirect.Allow"), TEXT("r.Lumen.Reflections.Allow"), TEXT("r.Lumen.FinalGatherMethod"), TEXT("r.Shadow.Virtual.Enable"),
			TEXT("r.Substrate"), TEXT("r.ScreenPercentage.Default"), TEXT("r.ScreenPercentage.Auto"),
			TEXT("s.LevelStreamingActorsUpdateTimeLimit"), TEXT("s.LevelStreamingComponentsRegistrationGranularity"),
			TEXT("s.LevelStreamingRouteActorInitializationGranularity"), TEXT("s.LevelStreamingRouteActorEndPlayForRemoveFromWorldGranularity"),
			TEXT("s.LevelStreamingComponentsUnregistrationGranularity"), TEXT("s.UnregisterComponentsTimeLimit"),
			TEXT("s.LevelStreamingAddPrimitiveGranularity"), TEXT("s.AsyncLoadingTimeLimit"),
			TEXT("r.PSOPrecache.KeepInMemoryUntilUsed"),
		};
		for (const TCHAR* CVarName : CVarNames)
		{
			if (const IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(CVarName))
			{
				Text += FString::Printf(TEXT("%s=%s\n"), CVarName, *Var->GetString());
			}
		}
		return Text;
	}

	struct FVVPerfPoseResult
	{
		FVector ActualLocation = FVector::ZeroVector;
		FRotator ActualRotation = FRotator::ZeroRotator;
		FRotator ControlRotation = FRotator::ZeroRotator;
		FIntPoint ViewportSize = FIntPoint::ZeroValue;
		bool bValid = false;
		TArray<double> FrameMs;
	};

	class FVVPerfCapture : public FTickableGameObject
	{
	public:
		FVVPerfCapture(UWorld* InWorld, const FString& InOutDir, int32 InFrames, bool bInCrossMode)
			: World(InWorld), OutDir(InOutDir), FramesPerPose(InFrames), bCrossMode(bInCrossMode)
		{
			if (!bCrossMode)
			{
				for (const FVVPerfPoseDef& Def : GPerfPoseDefs)
				{
					PoseDefs.Add(Def);
				}
				PoseResults.SetNum(PoseDefs.Num());
			}
		}

		virtual ETickableTickType GetTickableTickType() const override { return ETickableTickType::Conditional; }
		virtual bool IsTickable() const override { return !bFinished; }
		virtual UWorld* GetTickableGameObjectWorld() const override { return World.Get(); }
		virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(FVVPerfCapture, STATGROUP_Tickables); }
		virtual void Tick(float DeltaTime) override;

	private:
		enum class EStage : uint8 { WaitForPawn, Startup, Settle, ReadyHold, Warmup, Capture, BetweenPoses, CrossSettle, CrossReadyHold, CrossWarmup, CrossWalk };

		void SaveText(const FString& FileName, const FString& Text) const
		{
			FFileHelper::SaveStringToFile(Text, *FPaths::Combine(OutDir, FileName), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		}
		void StartPose(int32 Index);
		void HoldPose();
		void FinishAndExit();
		void BeginCross();
		void HoldCrossStart();
		void FinishCrossAndExit();

		TWeakObjectPtr<UWorld> World;
		FString OutDir;
		int32 FramesPerPose = 600;
		TArray<FVVPerfPoseDef> PoseDefs;
		TArray<FVVPerfPoseResult> PoseResults;
		int32 PoseIndex = 0;
		bool bCrossMode = false;
		bool bCrossAtBorder = false;
		bool bCrossAfter = false;
		double CrossWalkStart = 0.0;
		double CrossDistCm = 0.0;
		TArray<double> CrossFrameMs;
		TArray<double> CrossFrameDistCm;
		EStage Stage = EStage::WaitForPawn;
		double StageStart = 0.0;
		double LastTickTime = 0.0;
		bool bInitialized = false;
		bool bFinished = false;
	};

	FVVPerfCapture* GPerfCapture = nullptr;

	void FVVPerfCapture::StartPose(int32 Index)
	{
		UWorld* W = World.Get();
		APlayerController* PC = W ? UGameplayStatics::GetPlayerController(W, 0) : nullptr;
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!W || !PC || !Pawn)
		{
			Stage = EStage::WaitForPawn;
			return;
		}

		const FVVPerfPoseDef& Def = PoseDefs[Index];
		if (UCharacterMovementComponent* Move = Pawn->FindComponentByClass<UCharacterMovementComponent>())
		{
			Move->StopMovementImmediately();
			Move->SetMovementMode(MOVE_None);
		}
		Pawn->SetActorLocation(Def.Location, false, nullptr, ETeleportType::TeleportPhysics);
		Pawn->SetActorRotation(FRotator(0.0f, Def.Yaw, 0.0f), ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(Def.Pitch, Def.Yaw, 0.0f));
		PoseResults[Index].FrameMs.Reset();
		Stage = EStage::Settle;
		StageStart = FPlatformTime::Seconds();
	}

	// Keep the pawn exactly at the requested capture pose. The fast-travel chunk
	// hold releases the pawn to MOVE_Falling when a new ring loads, which would
	// drop a pose that sits above water (for example the Everglades) away from
	// its camera position. Poses must stay identical across runs.
	void FVVPerfCapture::HoldPose()
	{
		UWorld* W = World.Get();
		APlayerController* PC = W ? UGameplayStatics::GetPlayerController(W, 0) : nullptr;
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!W || !PC || !Pawn || !PoseDefs.IsValidIndex(PoseIndex))
		{
			return;
		}

		const FVVPerfPoseDef& Def = PoseDefs[PoseIndex];
		if (UCharacterMovementComponent* Move = Pawn->FindComponentByClass<UCharacterMovementComponent>())
		{
			if (Move->MovementMode != MOVE_None)
			{
				Move->StopMovementImmediately();
				Move->SetMovementMode(MOVE_None);
			}
		}
		if (!Pawn->GetActorLocation().Equals(Def.Location, 0.5))
		{
			Pawn->SetActorLocation(Def.Location, false, nullptr, ETeleportType::TeleportPhysics);
		}
	}

	void FVVPerfCapture::BeginCross()
	{
		UWorld* W = World.Get();
		APlayerController* PC = W ? UGameplayStatics::GetPlayerController(W, 0) : nullptr;
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!W || !PC || !Pawn)
		{
			Stage = EStage::WaitForPawn;
			return;
		}
		if (UCharacterMovementComponent* Move = Pawn->FindComponentByClass<UCharacterMovementComponent>())
		{
			Move->StopMovementImmediately();
			Move->SetMovementMode(MOVE_None);
		}
		Pawn->SetActorLocation(GCrossStart, false, nullptr, ETeleportType::TeleportPhysics);
		Pawn->SetActorRotation(FRotator(0.0f, 180.0f, 0.0f), ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(0.0f, 180.0f, 0.0f));
		CrossFrameMs.Reset();
		CrossFrameDistCm.Reset();
		CrossDistCm = 0.0;
		Stage = EStage::CrossSettle;
		StageStart = FPlatformTime::Seconds();
	}

	void FVVPerfCapture::HoldCrossStart()
	{
		UWorld* W = World.Get();
		APlayerController* PC = W ? UGameplayStatics::GetPlayerController(W, 0) : nullptr;
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!Pawn)
		{
			return;
		}
		if (UCharacterMovementComponent* Move = Pawn->FindComponentByClass<UCharacterMovementComponent>())
		{
			if (Move->MovementMode != MOVE_None)
			{
				Move->StopMovementImmediately();
				Move->SetMovementMode(MOVE_None);
			}
		}
		if (!Pawn->GetActorLocation().Equals(GCrossStart, 0.5))
		{
			Pawn->SetActorLocation(GCrossStart, false, nullptr, ETeleportType::TeleportPhysics);
		}
	}

	void FVVPerfCapture::FinishCrossAndExit()
	{
		FString Report;
		Report += TEXT("[meta]\n");
#if UE_BUILD_SHIPPING
		Report += TEXT("build=Shipping\n");
#else
		Report += TEXT("build=NonShipping\n");
#endif
		Report += FString::Printf(TEXT("engine=%s\n"), *FEngineVersion::Current().ToString(EVersionComponent::Patch));
		Report += FString::Printf(TEXT("finished_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S")));
		Report += TEXT("mode=border_cross\n");
		Report += FString::Printf(TEXT("speed_cm_s=%.1f\n"), GCrossSpeedCmPerSec);
		Report += FString::Printf(TEXT("start_world_cm=%.1f,%.1f,%.1f\n"), GCrossStart.X, GCrossStart.Y, GCrossStart.Z);
		Report += FString::Printf(TEXT("dir=%.10f,%.10f\n"), GCrossDir.X, GCrossDir.Y);
		Report += FString::Printf(TEXT("start_local=%.1f,55478.2\nborder_local_x=%.1f\nend_local_x=%.1f\nchunks=FL_32_23>FL_31_23\n"), GCrossStartLocalX, GCrossBorderLocalX, GCrossEndLocalX);
		Report += FString::Printf(TEXT("border_dist_cm=%.1f\nwalk_cm=%.1f\nwalk_s=%.2f\n"), GCrossBorderDistCm, CrossDistCm, GCrossWalkSeconds);
		Report += FString::Printf(TEXT("frames=%d\n"), CrossFrameMs.Num());
		int32 CrossingFrame = -1;
		double CrossingWalkS = 0.0;
		double TotalMs = 0.0;
		for (int32 Frame = 0; Frame < CrossFrameMs.Num(); ++Frame)
		{
			if (CrossingFrame < 0 && CrossFrameDistCm[Frame] >= GCrossBorderDistCm)
			{
				CrossingFrame = Frame;
				CrossingWalkS = TotalMs / 1000.0;
			}
			TotalMs += CrossFrameMs[Frame];
		}
		Report += FString::Printf(TEXT("crossing_frame=%d\ncrossing_walk_s=%.3f\n"), CrossingFrame, CrossingWalkS);
		Report += VVPerfCvarsText();
		Report += TEXT("[frames]\nidx,frame_ms,dist_cm\n");
		for (int32 Frame = 0; Frame < CrossFrameMs.Num(); ++Frame)
		{
			Report += FString::Printf(TEXT("%d,%.3f,%.1f\n"), Frame, CrossFrameMs[Frame], CrossFrameDistCm[Frame]);
		}
		SaveText(TEXT("crossing_raw.txt"), Report);
		SaveText(TEXT("done.txt"), FString::Printf(TEXT("done_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S"))));
		bFinished = true;
		FPlatformMisc::RequestExit(false);
	}

	void FVVPerfCapture::FinishAndExit()
	{
		FString Report;
		Report += TEXT("[meta]\n");
#if UE_BUILD_SHIPPING
		Report += TEXT("build=Shipping\n");
#else
		Report += TEXT("build=NonShipping\n");
#endif
		Report += FString::Printf(TEXT("engine=%s\n"), *FEngineVersion::Current().ToString(EVersionComponent::Patch));
		Report += FString::Printf(TEXT("finished_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S")));
		Report += FString::Printf(TEXT("frames_per_pose=%d\n"), FramesPerPose);
		Report += TEXT("settle_s=2.5\nready_hold_s=4.0\nwarmup_s=1.0\ntime_of_day=12.0\n");
		Report += VVPerfCvarsText();
		for (int32 Index = 0; Index < PoseDefs.Num(); ++Index)
		{
			const FVVPerfPoseDef& Def = PoseDefs[Index];
			const FVVPerfPoseResult& Res = PoseResults[Index];
			Report += FString::Printf(TEXT("[pose:%s]\n"), Def.Name);
			Report += FString::Printf(TEXT("coords_cm=%.1f,%.1f,%.1f\n"), Def.Location.X, Def.Location.Y, Def.Location.Z);
			Report += FString::Printf(TEXT("pitch=%.2f\nyaw=%.2f\n"), Def.Pitch, Def.Yaw);
			Report += FString::Printf(TEXT("actual_loc_cm=%.2f,%.2f,%.2f\n"), Res.ActualLocation.X, Res.ActualLocation.Y, Res.ActualLocation.Z);
			Report += FString::Printf(TEXT("actual_rot_pitch=%.2f\nactual_rot_yaw=%.2f\n"), Res.ActualRotation.Pitch, Res.ActualRotation.Yaw);
			Report += FString::Printf(TEXT("control_pitch=%.2f\ncontrol_yaw=%.2f\n"), Res.ControlRotation.Pitch, Res.ControlRotation.Yaw);
			Report += FString::Printf(TEXT("viewport=%dx%d\n"), Res.ViewportSize.X, Res.ViewportSize.Y);
			Report += FString::Printf(TEXT("actual_valid=%d\n"), Res.bValid ? 1 : 0);
			Report += FString::Printf(TEXT("frame_count=%d\n"), Res.FrameMs.Num());
			Report += TEXT("frame_ms=");
			for (int32 Frame = 0; Frame < Res.FrameMs.Num(); ++Frame)
			{
				if (Frame > 0)
				{
					Report += TEXT(",");
				}
				Report += FString::Printf(TEXT("%.3f"), Res.FrameMs[Frame]);
			}
			Report += TEXT("\n");
		}
		SaveText(TEXT("shipping_perf_raw.txt"), Report);
		SaveText(TEXT("done.txt"), FString::Printf(TEXT("done_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S"))));
		bFinished = true;
		FPlatformMisc::RequestExit(false);
	}

	void FVVPerfCapture::Tick(float DeltaTime)
	{
		UWorld* W = World.Get();
		if (!W || bFinished)
		{
			return;
		}

		const double Now = FPlatformTime::Seconds();
		const double IntervalMs = (LastTickTime > 0.0) ? (Now - LastTickTime) * 1000.0 : 0.0;
		LastTickTime = Now;

		if (Stage == EStage::Settle || Stage == EStage::ReadyHold || Stage == EStage::Warmup || Stage == EStage::Capture)
		{
			HoldPose();
		}
		if (Stage == EStage::CrossSettle || Stage == EStage::CrossReadyHold || Stage == EStage::CrossWarmup)
		{
			HoldCrossStart();
		}

		if (Stage == EStage::WaitForPawn)
		{
			APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
			APawn* Pawn = PC ? PC->GetPawn() : nullptr;
			if (!PC || !Pawn || !GEngine || !GEngine->GameViewport || !GEngine->GameViewport->Viewport)
			{
				return;
			}

			if (!bInitialized)
			{
				bInitialized = true;
				if (IConsoleVariable* VSync = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VSync")))
				{
					VSync->Set(0, ECVF_SetByCode);
				}
				if (IConsoleVariable* MaxFPS = IConsoleManager::Get().FindConsoleVariable(TEXT("t.MaxFPS")))
				{
					MaxFPS->Set(0, ECVF_SetByCode);
				}
				for (TActorIterator<AViceVersaDayNightCycle> It(W); It; ++It)
				{
					if (IsValid(*It))
					{
						It->bAnimate = false;
						It->SetTimeOfDay(12.0f);
						break;
					}
				}
				FString Started = TEXT("stage=started\n");
				Started += bCrossMode ? TEXT("mode=border_cross\n") : TEXT("mode=poses\n");
#if UE_BUILD_SHIPPING
				Started += TEXT("build=Shipping\n");
#else
				Started += TEXT("build=NonShipping\n");
#endif
				Started += FString::Printf(TEXT("engine=%s\n"), *FEngineVersion::Current().ToString(EVersionComponent::Patch));
				Started += FString::Printf(TEXT("started_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S")));
				Started += FString::Printf(TEXT("frames_per_pose=%d\n"), FramesPerPose);
				SaveText(TEXT("started.txt"), Started);
			}
			Stage = EStage::Startup;
			StageStart = Now;
			return;
		}

		if (Stage == EStage::Startup)
		{
			if (Now - StageStart >= 6.0)
			{
				if (bCrossMode)
				{
					BeginCross();
				}
				else
				{
					PoseIndex = 0;
					StartPose(0);
				}
			}
			return;
		}

		if (Stage == EStage::CrossSettle)
		{
			if (Now - StageStart >= 2.5)
			{
				SaveText(TEXT("cross_1_ready.txt"), FString::Printf(TEXT("pose=cross_before\ndist_cm=0.0\nready_unix_ms=%.0f\n"), (FDateTime::UtcNow() - FDateTime(1970, 1, 1)).GetTotalMilliseconds()));
				Stage = EStage::CrossReadyHold;
				StageStart = Now;
			}
			return;
		}

		if (Stage == EStage::CrossReadyHold)
		{
			if (Now - StageStart >= 4.0)
			{
				Stage = EStage::CrossWarmup;
				StageStart = Now;
			}
			return;
		}

		if (Stage == EStage::CrossWarmup)
		{
			if (Now - StageStart >= 1.0)
			{
				Stage = EStage::CrossWalk;
				CrossWalkStart = Now;
				LastTickTime = Now;
			}
			return;
		}

		if (Stage == EStage::CrossWalk)
		{
			// Continuous movement: the pawn position follows the wall clock at 600 cm/s.
			const double Elapsed = Now - CrossWalkStart;
			CrossDistCm = GCrossSpeedCmPerSec * Elapsed;
			APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
			APawn* Pawn = PC ? PC->GetPawn() : nullptr;
			if (Pawn)
			{
				const FVector Target = GCrossStart + GCrossDir * CrossDistCm;
				if (!Pawn->GetActorLocation().Equals(Target, 0.01))
				{
					Pawn->SetActorLocation(Target, false, nullptr, ETeleportType::TeleportPhysics);
				}
			}
			if (IntervalMs > 0.0 && CrossFrameMs.Num() < 6000)
			{
				CrossFrameMs.Add(IntervalMs);
				CrossFrameDistCm.Add(CrossDistCm);
			}
			if (!bCrossAtBorder && CrossDistCm >= GCrossBorderDistCm)
			{
				bCrossAtBorder = true;
				SaveText(TEXT("cross_2_ready.txt"), FString::Printf(TEXT("pose=cross_at\ndist_cm=%.1f\nready_unix_ms=%.0f\n"), CrossDistCm, (FDateTime::UtcNow() - FDateTime(1970, 1, 1)).GetTotalMilliseconds()));
			}
			if (!bCrossAfter && Elapsed >= GCrossAfterSeconds)
			{
				bCrossAfter = true;
				SaveText(TEXT("cross_3_ready.txt"), FString::Printf(TEXT("pose=cross_after\ndist_cm=%.1f\nready_unix_ms=%.0f\n"), CrossDistCm, (FDateTime::UtcNow() - FDateTime(1970, 1, 1)).GetTotalMilliseconds()));
			}
			if (Elapsed >= GCrossWalkSeconds)
			{
				FinishCrossAndExit();
			}
			return;
		}

		if (Stage == EStage::Settle)
		{
			if (Now - StageStart >= 2.5)
			{
				APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
				APawn* Pawn = PC ? PC->GetPawn() : nullptr;
				FVVPerfPoseResult& Res = PoseResults[PoseIndex];
				if (PC && Pawn)
				{
					Res.ActualLocation = Pawn->GetActorLocation();
					Res.ActualRotation = Pawn->GetActorRotation();
					Res.ControlRotation = PC->GetControlRotation();
					if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
					{
						Res.ViewportSize = GEngine->GameViewport->Viewport->GetSizeXY();
					}
					Res.bValid = true;
				}

				const FVVPerfPoseDef& Def = PoseDefs[PoseIndex];
				FString Ready;
				Ready += FString::Printf(TEXT("pose=%s\n"), Def.Name);
				Ready += FString::Printf(TEXT("index=%d\n"), PoseIndex);
				Ready += FString::Printf(TEXT("ready_utc=%s\n"), *FDateTime::UtcNow().ToString(TEXT("%Y-%m-%dT%H:%M:%S")));
				Ready += FString::Printf(TEXT("viewport=%dx%d\n"), Res.ViewportSize.X, Res.ViewportSize.Y);
				Ready += FString::Printf(TEXT("actual_loc_cm=%.2f,%.2f,%.2f\n"), Res.ActualLocation.X, Res.ActualLocation.Y, Res.ActualLocation.Z);
				Ready += FString::Printf(TEXT("control_pitch=%.2f\ncontrol_yaw=%.2f\n"), Res.ControlRotation.Pitch, Res.ControlRotation.Yaw);
				SaveText(FString::Printf(TEXT("pose_%d_%s_ready.txt"), PoseIndex + 1, Def.Name), Ready);
				Stage = EStage::ReadyHold;
				StageStart = Now;
			}
			return;
		}

		if (Stage == EStage::ReadyHold)
		{
			if (Now - StageStart >= 4.0)
			{
				Stage = EStage::Warmup;
				StageStart = Now;
			}
			return;
		}

		if (Stage == EStage::Warmup)
		{
			if (Now - StageStart >= 1.0)
			{
				Stage = EStage::Capture;
				StageStart = Now;
				LastTickTime = Now;
			}
			return;
		}

		if (Stage == EStage::Capture)
		{
			if (IntervalMs > 0.0)
			{
				PoseResults[PoseIndex].FrameMs.Add(IntervalMs);
			}
			if (PoseResults[PoseIndex].FrameMs.Num() >= FramesPerPose)
			{
				if (PoseIndex + 1 < PoseDefs.Num())
				{
					Stage = EStage::BetweenPoses;
					StageStart = Now;
				}
				else
				{
					FinishAndExit();
				}
			}
			return;
		}

		if (Stage == EStage::BetweenPoses)
		{
			if (Now - StageStart >= 0.3)
			{
				++PoseIndex;
				StartPose(PoseIndex);
			}
		}
	}
}

void VVStartPerfCaptureIfRequested(UWorld* World)
{
	if (!World || GPerfCapture != nullptr)
	{
		return;
	}

	FString OutDir;
	bool bCrossMode = false;
	if (FParse::Value(FCommandLine::Get(), TEXT("VVPerfCross="), OutDir) && !OutDir.IsEmpty())
	{
		bCrossMode = true;
	}
	else if (FParse::Value(FCommandLine::Get(), TEXT("VVPerfCapture="), OutDir) && !OutDir.IsEmpty())
	{
		bCrossMode = false;
	}
	else
	{
		return;
	}

	OutDir = FPaths::ConvertRelativePathToFull(OutDir);
	IFileManager::Get().MakeDirectory(*OutDir, true);

	int32 Frames = 600;
	FParse::Value(FCommandLine::Get(), TEXT("VVPerfFrames="), Frames);
	Frames = FMath::Clamp(Frames, 60, 5000);

	GPerfCapture = new FVVPerfCapture(World, OutDir, Frames, bCrossMode);
}

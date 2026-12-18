#include "ViceVersaChunkStreamer.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
	// State-grid metres to Unreal world cm: X = x * 100 + 8134827, Y = -y * 100 - 4825420.
	// The state stands upright (north = -Y); its flat north border lies on the ocean plane's north edge.
	constexpr double ChunkWorldOriginX = 81348.27;
	constexpr double ChunkWorldOriginY = -48254.20;

	// Start loading the next column/row of chunks when the player is this close to the chunk edge.
	// At walking speed (450 cm/s) 300 m gives about 66 seconds for the new chunks to load and
	// register before the player reaches the border.
	constexpr double ChunkPrefetchCm = 30000.0;

	void SetStreamingFloatCVar(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Var->Set(Value, ECVF_SetByCode);
		}
	}

	void SetStreamingIntCVar(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Var->Set(Value, ECVF_SetByCode);
		}
	}
}

AViceVersaChunkStreamer::AViceVersaChunkStreamer()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
}

void AViceVersaChunkStreamer::BeginPlay()
{
	Super::BeginPlay();

	AllNames.Reset();
	for (const FString& Name : ChunkNames)
	{
		AllNames.Add(FName(*Name));
	}

	// Stream new chunks in small steps: check the frame budget after every component and actor
	// instead of every 10, so a chunk with many instanced layers does not add in one long frame.
	SetStreamingIntCVar(TEXT("s.LevelStreamingComponentsRegistrationGranularity"), 1);
	SetStreamingFloatCVar(TEXT("s.LevelStreamingActorsUpdateTimeLimit"), 2.5f);
	SetStreamingIntCVar(TEXT("s.LevelStreamingRouteActorInitializationGranularity"), 1);
	SetStreamingIntCVar(TEXT("s.LevelStreamingRouteActorEndPlayForRemoveFromWorldGranularity"), 1);
	SetStreamingIntCVar(TEXT("s.LevelStreamingComponentsUnregistrationGranularity"), 1);
	SetStreamingFloatCVar(TEXT("s.UnregisterComponentsTimeLimit"), 1.0f);
	SetStreamingIntCVar(TEXT("s.LevelStreamingAddPrimitiveGranularity"), 16);
	SetStreamingFloatCVar(TEXT("s.AsyncLoadingTimeLimit"), 2.5f);
	SetStreamingIntCVar(TEXT("r.PSOPrecache.KeepInMemoryUntilUsed"), 1);

	UE_LOG(LogTemp, Display, TEXT("FloridaChunks: streamer ready, %d chunk names in %s"), AllNames.Num(), *ChunkFolder);
}

FString AViceVersaChunkStreamer::ChunkName(int32 IX, int32 IY)
{
	return FString::Printf(TEXT("FL_%02d_%02d"), IX, IY);
}

void AViceVersaChunkStreamer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld())
	{
		return;
	}

	APlayerController* PC = World->GetFirstPlayerController();
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		return;
	}

	const FVector P = Pawn->GetActorLocation();
	const double LX = P.X * 0.01 - ChunkWorldOriginX;
	const double LY = ChunkWorldOriginY - P.Y * 0.01;
	const int32 CX = FMath::FloorToInt((LX - GridOrigin.X) / ChunkSize);
	const int32 CY = FMath::FloorToInt((LY - GridOrigin.Y) / ChunkSize);

	LoadTimer += DeltaSeconds;

	if (CX != LastCX || CY != LastCY)
	{
		LastCX = CX;
		LastCY = CY;
		RebuildQueue(CX, CY);
		UpdateChunks(World);
	}

	// Prefetch the next column/row (and corner) when the player gets close to a chunk edge.
	// The chunks are then already loaded and added to the world before the player crosses the
	// border, so the border itself does no loading and does not hitch.
	{
		const double LocalX = LX - (GridOrigin.X + static_cast<double>(CX) * ChunkSize);
		const double LocalY = LY - (GridOrigin.Y + static_cast<double>(CY) * ChunkSize);
		const double ToLowX = LocalX * 100.0;
		const double ToHighX = (ChunkSize - LocalX) * 100.0;
		const double ToLowY = LocalY * 100.0;
		const double ToHighY = (ChunkSize - LocalY) * 100.0;
		const bool bLowX = ToLowX < ChunkPrefetchCm;
		const bool bHighX = ToHighX < ChunkPrefetchCm;
		const bool bLowY = ToLowY < ChunkPrefetchCm;
		const bool bHighY = ToHighY < ChunkPrefetchCm;

		auto QueueCell = [this](int32 IX, int32 IY)
		{
			const FName Name(*ChunkName(IX, IY));
			if (!AllNames.Contains(Name) || Loaded.Contains(Name) || Missing.Contains(Name) || PendingLoad.Contains(Name))
			{
				return;
			}
			PendingLoad.Add(Name);
			PendingCells.Add(FIntPoint(IX, IY));
			UE_LOG(LogTemp, Display, TEXT("FloridaChunks: prefetch %s"), *Name.ToString());
		};

		if (bLowX)
		{
			for (int32 IY = CY - 1; IY <= CY + 1; ++IY)
			{
				QueueCell(CX - 2, IY);
			}
		}
		if (bHighX)
		{
			for (int32 IY = CY - 1; IY <= CY + 1; ++IY)
			{
				QueueCell(CX + 2, IY);
			}
		}
		if (bLowY)
		{
			for (int32 IX = CX - 1; IX <= CX + 1; ++IX)
			{
				QueueCell(IX, CY - 2);
			}
		}
		if (bHighY)
		{
			for (int32 IX = CX - 1; IX <= CX + 1; ++IX)
			{
				QueueCell(IX, CY + 2);
			}
		}
		if (bLowX && bLowY) { QueueCell(CX - 2, CY - 2); }
		if (bLowX && bHighY) { QueueCell(CX - 2, CY + 2); }
		if (bHighX && bLowY) { QueueCell(CX + 2, CY - 2); }
		if (bHighX && bHighY) { QueueCell(CX + 2, CY + 2); }
	}

	if (PendingLoad.Num() > 0 && LoadTimer >= LoadInterval)
	{
		LoadTimer = 0.0f;
		const FName Name = PendingLoad[0];
		PendingLoad.RemoveAt(0);
		PendingCells.RemoveAt(0);
		LoadOne(World, Name);
	}
}

void AViceVersaChunkStreamer::RebuildQueue(int32 CX, int32 CY)
{
	// Drop the old queue; the desired set is rebuilt from the player chunk.
	PendingLoad.Reset();
	PendingCells.Reset();

	for (int32 DY = -LoadRadius; DY <= LoadRadius; ++DY)
	{
		for (int32 DX = -LoadRadius; DX <= LoadRadius; ++DX)
		{
			const int32 IX = CX + DX;
			const int32 IY = CY + DY;
			const FName Name(*ChunkName(IX, IY));
			if (!AllNames.Contains(Name) || Loaded.Contains(Name) || Missing.Contains(Name))
			{
				continue;
			}
			PendingLoad.Add(Name);
			PendingCells.Add(FIntPoint(IX, IY));
		}
	}

	// Nearest chunks first so the ground under the player appears before the rim.
	PendingCells.Sort([CX, CY](const FIntPoint& A, const FIntPoint& B)
	{
		const int32 DA = FMath::Max(FMath::Abs(A.X - CX), FMath::Abs(A.Y - CY));
		const int32 DB = FMath::Max(FMath::Abs(B.X - CX), FMath::Abs(B.Y - CY));
		return DA < DB;
	});
	// Sort only the cells; rebuild the names in the same order.
	TArray<FName> Names;
	for (const FIntPoint& Cell : PendingCells)
	{
		Names.Add(FName(*ChunkName(Cell.X, Cell.Y)));
	}
	PendingLoad = MoveTemp(Names);
}

void AViceVersaChunkStreamer::UpdateChunks(UWorld* World)
{
	TArray<FName> ToUnload;
	for (const TPair<FName, TObjectPtr<ULevelStreamingDynamic>>& Pair : Loaded)
	{
		const FString Name = Pair.Key.ToString();
		int32 IX = 0, IY = 0;
		if (Name.Len() < 8 || !Name.StartsWith(TEXT("FL_")))
		{
			continue;
		}
		IX = FCString::Atoi(*Name.Mid(3, 2));
		IY = FCString::Atoi(*Name.Mid(6, 2));
		const int32 D = FMath::Max(FMath::Abs(IX - LastCX), FMath::Abs(IY - LastCY));
		if (D > UnloadRadius)
		{
			ToUnload.Add(Pair.Key);
		}
	}

	for (const FName& Name : ToUnload)
	{
		if (TObjectPtr<ULevelStreamingDynamic>* Found = Loaded.Find(Name))
		{
			if (ULevelStreamingDynamic* LS = Found->Get())
			{
				LS->SetShouldBeLoaded(false);
				LS->SetShouldBeVisible(false);
				LS->SetIsRequestingUnloadAndRemoval(true);
			}
			Loaded.Remove(Name);
			UE_LOG(LogTemp, Display, TEXT("FloridaChunks: unload %s (%d loaded)"), *Name.ToString(), Loaded.Num());
		}
	}
}

void AViceVersaChunkStreamer::LoadOne(UWorld* World, FName Name)
{
	bool bOk = false;
	const FString LongName = ChunkFolder + Name.ToString();
	ULevelStreamingDynamic* LS = ULevelStreamingDynamic::LoadLevelInstance(
		World, LongName, FVector::ZeroVector, FRotator::ZeroRotator, bOk, Name.ToString());
	if (bOk && LS)
	{
		// Never block the game thread for a chunk package; the streaming budget adds it in steps.
		LS->bShouldBlockOnLoad = false;
		LS->bShouldBlockOnUnload = false;
		Loaded.Add(Name, LS);
		UE_LOG(LogTemp, Display, TEXT("FloridaChunks: load %s (%d loaded)"), *Name.ToString(), Loaded.Num());
	}
	else
	{
		Missing.Add(Name);
		UE_LOG(LogTemp, Warning, TEXT("FloridaChunks: FAILED to load %s"), *LongName);
	}
}

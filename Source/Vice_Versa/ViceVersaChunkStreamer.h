#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaChunkStreamer.generated.h"

class ULevelStreamingDynamic;

/**
 * Keeps a small ring of Florida state chunk levels loaded around the player.
 * The chunk maps hold the ground meshes and instanced layers of one 20 km chunk
 * each. Unloaded chunks cost nothing, so the whole state stays playable on a
 * small video memory budget. The hand-built Tampa map, the airport and the
 * South Florida grid stay in L_ViceVersa and are not streamed here.
 */
UCLASS()
class VICE_VERSA_API AViceVersaChunkStreamer : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaChunkStreamer();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Folder of the streamed chunk maps, with a trailing slash. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString ChunkFolder = TEXT("/Game/ViceVersa/Maps/FloridaState/");

	/** Names of the chunk levels that exist, for example FL_03_07. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	TArray<FString> ChunkNames;

	/** Grid origin in local metres (same frame as the chunk data). */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FVector2D GridOrigin = FVector2D(-520000.0, -412200.0);

	/** Width of one chunk in metres. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float ChunkSize = 20000.0f;

	/** Chunks within this many cells of the player chunk are kept loaded (1 = 3 x 3). */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	int32 LoadRadius = 1;

	/** Chunks farther than this many cells are unloaded. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	int32 UnloadRadius = 2;

	/** Seconds between two chunk load requests. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float LoadInterval = 0.25f;

	UFUNCTION(BlueprintPure, Category = "Vice Versa")
	int32 GetLoadedChunkCount() const { return Loaded.Num(); }

private:
	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<ULevelStreamingDynamic>> Loaded;

	TSet<FName> AllNames;
	TSet<FName> Missing;
	TArray<FName> PendingLoad;
	TArray<FIntPoint> PendingCells;
	int32 LastCX = TNumericLimits<int32>::Max();
	int32 LastCY = TNumericLimits<int32>::Max();
	float LoadTimer = 0.0f;

	void RebuildQueue(int32 CX, int32 CY);
	void LoadOne(UWorld* World, FName Name);
	static FString ChunkName(int32 IX, int32 IY);
	void UpdateChunks(UWorld* World);
};

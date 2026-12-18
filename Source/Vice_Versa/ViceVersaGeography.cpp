#include "ViceVersaGeography.h"

#include "Async/Async.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/Archive.h"

namespace PaperFL
{
constexpr int32 TileCm = 51200;
constexpr int32 GridSpacingCm = 3200;
constexpr int32 Cells = TileCm / GridSpacingCm;
constexpr int32 StreamRadius = 2;

static FVector Origin(FIntPoint Key)
{
	return FVector(Key.X * double(TileCm), Key.Y * double(TileCm), 0);
}

struct FEntry
{
	FIntPoint Key;
	int64 Offset;
	int32 Bytes;
	int32 Records;
};
static_assert(sizeof(FEntry) == 24);

// All file access (including index loading) belongs to one sequential worker per world.
// The game thread never waits for IO or passes a UObject to that worker.
struct FLayer
{
	TUniquePtr<FArchive> File;
	TArray<FEntry> Index;

	static bool Less(const FIntPoint& A, const FIntPoint& B)
	{
		return A.X == B.X ? A.Y < B.Y : A.X < B.X;
	}

	bool Open(const TCHAR* Name, const ANSICHAR* Magic, int32 Spacing)
	{
		const FString Path = FPaths::ProjectContentDir() / TEXT("ViceVersa/Geography") / Name;
		File.Reset(IFileManager::Get().CreateFileReader(*Path));
		if (!File || File->TotalSize() < 16) return false;
		int32 Header[4];
		File->Serialize(Header, sizeof(Header));
		const int32 Count = Header[2];
		if (File->IsError() || FMemory::Memcmp(Header, Magic, 4) || Header[1] != TileCm / 100 ||
			Header[3] != Spacing || Count < 1 || Count > 1000000 || 16 + Count * 24 > File->TotalSize())
			return false;

		Index.SetNumUninitialized(Count);
		File->Serialize(Index.GetData(), Count * 24);
		bool bSorted = true;
		int64 Expected = 16 + Count * 24;
		for (int32 I = 0; I < Count; ++I)
		{
			const FEntry& Entry = Index[I];
			if (File->IsError() || Entry.Offset != Expected || Entry.Bytes < 1 || Entry.Bytes > 8388608 ||
				Entry.Records < 1 || Entry.Records > Entry.Bytes || Expected + Entry.Bytes > File->TotalSize())
			{
				Index.Reset();
				return false;
			}
			if (I && Less(Entry.Key, Index[I - 1].Key)) bSorted = false;
			Expected += Entry.Bytes;
		}
		if (!bSorted) Index.Sort([](const FEntry& A, const FEntry& B){ return Less(A.Key, B.Key); });
		return true;
	}

	int32 Read(FIntPoint Key, TArray<uint8>& Out)
	{
		Out.Reset();
		int32 Lo = 0, Hi = Index.Num();
		while (Lo < Hi)
		{
			const int32 Mid = (Lo + Hi) / 2;
			const FEntry& Entry = Index[Mid];
			if (Entry.Key == Key)
			{
				Out.SetNumUninitialized(Entry.Bytes);
				File->Seek(Entry.Offset);
				File->Serialize(Out.GetData(), Entry.Bytes);
				if (!File->IsError()) return Entry.Records;
				Out.Reset();
				return 0;
			}
			if (Less(Entry.Key, Key)) Lo = Mid + 1;
			else Hi = Mid;
		}
		return 0;
	}
};

struct FCatalog
{
	FLayer Dem, Roads, Buildings, Cover;
	bool bOpened = false;

	void Open()
	{
		if (bOpened) return;
		bOpened = true;
		if (!Dem.Open(TEXT("Elevation.pft"), "PFE1", 32) ||
			!Roads.Open(TEXT("Streets.pft"), "PFS1", 0) ||
			!Buildings.Open(TEXT("Buildings.pft"), "PFB1", 0))
		{
			UE_LOG(LogTemp, Error, TEXT("Paper Florida: missing or invalid geography. Check LFS and staged data."));
		}
		Cover.Open(TEXT("Cover.pft"), "PFC1", 32);
		UE_LOG(LogTemp, Display, TEXT("Paper Florida tiles: elevation %d, streets %d, buildings %d, cover %d"),
			Dem.Index.Num(), Roads.Index.Num(), Buildings.Index.Num(), Cover.Index.Num());
	}
};

struct FMesh : FProcMeshSection
{
	void Face(FVector A, FVector B, FVector C, const FVector* D, FColor Color)
	{
		const FVector Normal = FVector::CrossProduct(C - A, B - A).GetSafeNormal();
		if (Normal.IsNearlyZero()) return;
		const uint32 Start = ProcVertexBuffer.Num();
		const FColor Ink = FLinearColor::FromSRGBColor(Color).ToFColor(false);
		auto Vertex = [&](FVector P)
		{
			FProcMeshVertex& V = ProcVertexBuffer.AddDefaulted_GetRef();
			V.Position = P;
			V.Color = Ink;
			V.Normal = Normal;
			V.UV0 = FVector2D(P.X, P.Y + P.Z) / 100.0;
			SectionLocalBox += P;
		};
		Vertex(A);
		Vertex(B);
		Vertex(C);
		ProcIndexBuffer.Append({Start, Start + 1, Start + 2});
		if (D)
		{
			Vertex(*D);
			ProcIndexBuffer.Append({Start, Start + 2, Start + 3});
		}
	}
	void Tri(FVector A, FVector B, FVector C, FColor Color) { Face(A, B, C, nullptr, Color); }
	void Quad(FVector A, FVector B, FVector C, FVector D, FColor Color) { Face(A, B, C, &D, Color); }
};

// Authored districts have baked street decks at Z=0. Feather into the survey over 400 m.
static double DistrictWeight(double X, double Y)
{
	static constexpr int32 Cities[][2] = {
		{739606,303471}, {23177524,24448295}, {6957735,37940962}, {11381830,-6176078},
		{8776498,-25993728}, {-16429709,-27671776}, {-44689015,-28548559}
	};
	double D = FMath::Max(FMath::Abs(X-23796315)-62500, FMath::Abs(Y-24378121)-115000);
	for (const auto& Center : Cities)
	{
		D = FMath::Min(D, FMath::Max(FMath::Abs(X-Center[0]), FMath::Abs(Y-Center[1])) - 80000);
	}
	const double T = FMath::Clamp(D / 40000.0, 0.0, 1.0);
	return T * T * (3.0 - 2.0 * T);
}

struct FGround
{
	// Adjacent DEM nodes support overhanging footprints and pavement on both sides of a seam.
	static constexpr int32 Side = Cells * 3 + 1;
	double H[Side][Side] = {};
	void Load(FLayer& Layer, FIntPoint Key)
	{
		TArray<uint8> Data;
		const FVector Base = Origin(Key);
		for (int32 J = -1; J <= 1; ++J)
		for (int32 I = -1; I <= 1; ++I)
		{
			if (!Layer.Read(Key + FIntPoint(I,J), Data) || Data.Num() != 578) continue;
			for (int32 Y = 0; Y <= Cells; ++Y)
			for (int32 X = 0; X <= Cells; ++X)
			{
				int16 Height;
				FMemory::Memcpy(&Height, Data.GetData() + 2 * (Y * 17 + X), 2);
				const int32 U = I * Cells + X, V = J * Cells + Y;
				// Preserve the coastline, sea and base-plane collision in lowlands.
				if (Height > 120)
					H[V+Cells][U+Cells] = (Height - 120.0) * DistrictWeight(Base.X + U*GridSpacingCm, Base.Y + V*GridSpacingCm);
			}
		}
	}
	double Z(FVector2D P) const
	{
		const double U = FMath::Clamp(P.X / GridSpacingCm + Cells, 0.0, Side-1.0);
		const double V = FMath::Clamp(P.Y / GridSpacingCm + Cells, 0.0, Side-1.0);
		const int32 X = FMath::Min(int32(U), Side-2), Y = FMath::Min(int32(V), Side-2);
		const double A = U-X, B = V-Y;
		// Use the exact same diagonal as the two triangles of the rendered surface.
		return H[Y][X]*(1.0-FMath::Max(A,B)) + H[Y+1][X+1]*FMath::Min(A,B) +
			(A > B ? (A-B)*H[Y][X+1] : (B-A)*H[Y+1][X]);
	}
};

#include "PaperBuilding.inl"
#include "PaperRoad.inl"

static FColor LandInk(uint8 Cover)
{
	switch (Cover)
	{
	case 10: return FColor(92,163,89);
	case 20: return FColor(148,179,92);
	case 40: return FColor(184,195,103);
	case 50: return FColor(156,191,115);
	case 60: return FColor(234,215,167);
	case 90: return FColor(103,172,136);
	case 95: return FColor(77,150,111);
	default: return FColor(143,190,98);
	}
}

// Two intersecting paper silhouettes keep the canopy visible from either street.
static void Tree(FMesh& Mesh, const FVector& P, double Size, uint32 Seed)
{
	const bool bPalm = (Seed & 0x80000000u) != 0;
	const FVector Up(0, 0, Size);
	const FColor Leaf = (Seed & 1) ? FColor(71, 158, 77) : FColor(103, 177, 82);
	const FColor Shade(36, 115, 74);
	for (int32 Axis = 0; Axis < 2; ++Axis)
	{
		const FVector R = (Axis ? FVector::RightVector : FVector::ForwardVector) * Size;
		const FVector Trunk = R * (bPalm ? .016 : .029);
		const FVector Center = P + Up * (bPalm ? .78 : .66);
		Mesh.Quad(P - Trunk - Up*.05, Center - Trunk, Center + Trunk, P + Trunk - Up*.05, FColor(128,84,59));
		if (bPalm)
		{
			for (int32 Sign : {-1, 1})
			{
				const FVector Side = R * Sign;
				Mesh.Quad(Center + Side*.16 + Up*.13, Center + Side*.32 - Up*.11,
					Center + Side*.15 + Up*.03, Center - Up*.028, Sign < 0 ? Leaf : Shade);
			}
			Mesh.Tri(Center - R*.07, Center + R*.09 + Up*.22, Center + R*.065, Leaf);
		}
		else
		{
			const FVector L = Center - R*.40, H = Center + R*.39;
			Mesh.Quad(L, Center - R*.25 + Up*.31, Center + R*.18 + Up*.34, H, Leaf);
			Mesh.Quad(L, H, Center + R*.23 - Up*.22, Center - R*.27 - Up*.25, Shade);
		}
	}
}

struct FTile
{
	FIntPoint Key;
	FGround Ground;
	FMesh Solid, Detail;
	bool Occupied[Cells][Cells] = {};

	// Keep the stylized vegetation clear of the map features in this cell.
	void Mark(FVector2D A, FVector2D B, double Margin)
	{
		auto Cell = [](double Q){ return FMath::Clamp(FMath::FloorToInt32(Q/GridSpacingCm), 0, Cells-1); };
		const int32 X1 = Cell(FMath::Max(A.X,B.X)+Margin), Y1 = Cell(FMath::Max(A.Y,B.Y)+Margin);
		for (int32 Y = Cell(FMath::Min(A.Y,B.Y)-Margin); Y <= Y1; ++Y)
		for (int32 X = Cell(FMath::Min(A.X,B.X)-Margin); X <= X1; ++X)
			Occupied[Y][X] = true;
	}

	void Vectors(FLayer& Layer, bool bBuilding)
	{
		TArray<uint8> Bytes;
		const int32 Records = Layer.Read(Key, Bytes);
		TArray<FVector2D> Points;
		int32 Cursor = 0;
		for (int32 R = 0; R < Records; ++R)
		{
			const int32 HeaderBytes = bBuilding ? 4 : 6;
			if (Cursor + HeaderBytes > Bytes.Num()) return;
			const uint8* Header = Bytes.GetData() + Cursor;
			uint16 Dim, N;
			FMemory::Memcpy(&Dim, Header, 2);
			FMemory::Memcpy(&N, Header+2, 2);
			Cursor += HeaderBytes;
			if (N < (bBuilding ? 3 : 2) || Cursor + N*8 > Bytes.Num()) return;
			Points.Reset(N);
			FBox2D Bounds(ForceInit);
			for (int32 I = 0; I < N; ++I)
			{
				int32 XY[2];
				FMemory::Memcpy(XY, Bytes.GetData()+Cursor, 8);
				Cursor += 8;
				if (FMath::Abs(double(XY[0])) > 1000000 || FMath::Abs(double(XY[1])) > 1000000) return;
				const FVector2D P(XY[0],XY[1]);
				Bounds += P;
				if (!bBuilding && I) Mark(Points.Last(),P,Dim*.5+300);
				Points.Add(P);
			}
			if (!Solid.bEnableCollision)
			{
				// Beyond the playable ring keep real silhouettes and road alignments
				// without window layers, painted details, small paths or physics.
				if (bBuilding)
				{
					const double Z = Ground.Z(Bounds.GetCenter()) + Dim * 10.0;
					FlatRoof(Solid, Points, Z, FColor(105,104,116));
					if (Dim > 0)
					{
						for (int32 I = 0; I < N; ++I)
						{
							const FVector2D A = Points[I], B = Points[(I+1)%N];
							Solid.Quad(FVector(A,Ground.Z(A)-25),FVector(B,Ground.Z(B)-25),
								FVector(B,Z),FVector(A,Z), FColor(221,197,160));
						}
					}
				}
				else if (Header[4] == 0 || Header[4] == 4)
				{
					for (int32 I = 1; I < N; ++I)
					{
						const FVector2D A = Points[I-1], B = Points[I];
						const FVector2D Offset = FVector2D(A.Y-B.Y,B.X-A.X).GetSafeNormal() * (Dim*.5);
						const FVector2D Corners[] = {A-Offset,A+Offset,B+Offset,B-Offset};
						RoadPatch(Solid, Ground, Corners, 4, FColor(83,85,105), 3.65);
					}
				}
			}
			else if (bBuilding)
			{
				Mark(Bounds.Min, Bounds.Max, 200);
				Building(Solid, Detail, Points, Dim*10.0, Ground, HashCombineFast(GetTypeHash(Key),uint32(R)));
			}
			else Road(Solid, Detail, Points, Dim, Header[4], Header[5], Ground);
		}
	}

	void Build(FCatalog& Catalog, FIntPoint InKey)
	{
		Key = InKey;
		Catalog.Open();
		Ground.Load(Catalog.Dem, Key);
		// A raised node contributes to four ground cells. Keep the original
		// shoreline wherever one of those cells is outside Florida's land mask.
		// The same halo is needed by road strips and footprints crossing a seam.
		TArray<uint8> Cover, Dem;
		for (int32 J = -1; J <= 1 && Catalog.Cover.Index.Num(); ++J)
		for (int32 I = -1; I <= 1; ++I)
		{
			Catalog.Cover.Read(Key + FIntPoint(I,J), Cover);
			for (int32 Y = 0; Y < Cells; ++Y)
			for (int32 X = 0; X < Cells; ++X)
			{
				if (Cover.Num() == Cells*Cells && Cover[Y*Cells+X] != 0) continue;
				const int32 U = (I+1)*Cells+X, V = (J+1)*Cells+Y;
				Ground.H[V][U] = Ground.H[V+1][U] = 0;
				Ground.H[V][U+1] = Ground.H[V+1][U+1] = 0;
			}
		}

		// Border.pft carries only the join to the non-playable mainland.
		// Keep the 1.4 MB overlay immutable across workers, with no shared file cursor.
		static const TMap<FIntPoint,TArray<uint8>> Border = []()
		{
			TMap<FIntPoint,TArray<uint8>> Tiles;
			FLayer Layer;
			if (Layer.Open(TEXT("Border.pft"), "PFE1", 32))
			{
				Tiles.Reserve(Layer.Index.Num());
				for (const FEntry& Entry : Layer.Index)
					if (Entry.Bytes == 578) Layer.Read(Entry.Key, Tiles.Add(Entry.Key));
			}
			UE_LOG(LogTemp, Display, TEXT("Paper Florida border: %d height tiles"), Tiles.Num());
			return Tiles;
		}();
		const FVector Base = Origin(Key);
		for (int32 J = -1; J <= 1; ++J)
		for (int32 I = -1; I <= 1; ++I)
		{
			const TArray<uint8>* Data = Border.Find(Key + FIntPoint(I,J));
			if (!Data || Data->Num() != 578) continue;
			for (int32 Y = 0; Y <= Cells; ++Y)
			for (int32 X = 0; X <= Cells; ++X)
			{
				int16 Height;
				FMemory::Memcpy(&Height, Data->GetData()+2*(Y*(Cells+1)+X), 2);
				if (Height == -32768) continue;
				const int32 U = I*Cells+X, V = J*Cells+Y;
				Ground.H[V+Cells][U+Cells] = FMath::Max(0.,Height-120.) *
					DistrictWeight(Base.X+U*GridSpacingCm, Base.Y+V*GridSpacingCm);
			}
		}
		Vectors(Catalog.Buildings, true);
		Vectors(Catalog.Roads, false);
		Catalog.Cover.Read(Key, Cover);
		Catalog.Dem.Read(Key, Dem);
		constexpr int32 Pitch = GridSpacingCm / 8;
		constexpr int32 Side = Cells * 8;
		bool Blocked[Side][Side] = {};
		const auto Bin = [](double V){ return FMath::Clamp(FMath::FloorToInt32(V/Pitch), 0, Side-1); };
		// Project upward-facing roofs, road decks, walks and cycle lanes before adding terrain.
		const auto Exclude = [&](const FMesh& Mesh)
		{
			const auto& Vertices = Mesh.ProcVertexBuffer;
			const auto& Indices = Mesh.ProcIndexBuffer;
			for (int32 I = 0; I + 2 < Indices.Num(); I += 3)
			{
				if (Vertices[Indices[I]].Normal.Z <= 0) continue;
				const FVector2D A(Vertices[Indices[I]].Position), B(Vertices[Indices[I+1]].Position), C(Vertices[Indices[I+2]].Position);
				constexpr double Pad = 310.;
				const int32 Left = Bin(FMath::Min3(A.X,B.X,C.X)-Pad), Right = Bin(FMath::Max3(A.X,B.X,C.X)+Pad);
				const int32 Top = Bin(FMath::Min3(A.Y,B.Y,C.Y)-Pad), Bottom = Bin(FMath::Max3(A.Y,B.Y,C.Y)+Pad);
				const FVector2D AB = B-A, BC = C-B, CA = A-C;
				const double U = Pad*AB.Size(), V = Pad*BC.Size(), W = Pad*CA.Size();
				for (int32 Y = Top; Y <= Bottom; ++Y)
				for (int32 X = Left; X <= Right; ++X)
				{
					if (Blocked[Y][X]) continue;
					const FVector2D Q(X*Pitch + Pitch/2, Y*Pitch + Pitch/2);
					if ((AB ^ (Q-A)) <= U && (BC ^ (Q-B)) <= V && (CA ^ (Q-C)) <= W)
						Blocked[Y][X] = true;
				}
			}
		};
		const bool bForest = Cover.Num() == Cells*Cells && (Cover.Contains(10) || Cover.Contains(95));
		if (bForest && Solid.bEnableCollision)
		{
			Exclude(Solid);
			Exclude(Detail);
			// Footprints are filed by centroid. A neighbouring roof can extend into this tile.
			TArray<uint8> Bytes;
			for (int32 J = -1; J <= 1; ++J)
			for (int32 I = -1; I <= 1; ++I)
			{
				if (I == 0 && J == 0) continue;
				const int32 Count = Catalog.Buildings.Read(Key + FIntPoint(I,J), Bytes);
				int32 Cursor = 0;
				for (int32 R = 0; R < Count && Cursor+4 <= Bytes.Num(); ++R)
				{
					uint16 N;
					FMemory::Memcpy(&N, Bytes.GetData()+Cursor+2, 2);
					Cursor += 4;
					if (N < 3 || Cursor+8*N > Bytes.Num()) break;
					FBox2D Bounds(ForceInit);
					for (int32 K = 0; K < N; ++K)
					{
						int32 XY[2];
						FMemory::Memcpy(XY, Bytes.GetData()+Cursor, 8);
						Cursor += 8;
						Bounds += FVector2D(double(XY[0])+I*TileCm, double(XY[1])+J*TileCm);
					}
					if (Bounds.Max.X < -310 || Bounds.Min.X > TileCm+310 ||
						Bounds.Max.Y < -310 || Bounds.Min.Y > TileCm+310) continue;
					const int32 MaxX = Bin(Bounds.Max.X+310), MaxY = Bin(Bounds.Max.Y+310);
					for (int32 Y = Bin(Bounds.Min.Y-310); Y <= MaxY; ++Y)
					for (int32 X = Bin(Bounds.Min.X-310); X <= MaxX; ++X)
						Blocked[Y][X] = true;
				}
			}
		}
		const auto Dry = [&](int32 X, int32 Y)
		{
			if (Dem.Num() != (Cells+1)*(Cells+1)*2) return false;
			int16 H;
			FMemory::Memcpy(&H, Dem.GetData()+2*(Y*(Cells+1)+X), 2);
			return H != -32768;
		};
		for (int32 Y = 0; Y < Cells; ++Y)
		for (int32 X = 0; X < Cells; ++X)
		{
			const int32 Id = Y*Cells + X;
			const uint8 ClassId = Cover.Num() == Cells*Cells ? Cover[Id] : 0;
			auto Point = [&](int32 U, int32 V){ return FVector(U*GridSpacingCm, V*GridSpacingCm, Ground.H[V+Cells][U+Cells]); };
			const FVector A = Point(X,Y), B = Point(X,Y+1), C = Point(X+1,Y+1), D = Point(X+1,Y);
			if (A.Z + B.Z + C.Z + D.Z > .1)
				Solid.Quad(A,B,C,D,LandInk(ClassId));
			if (!Solid.bEnableCollision || (ClassId != 10 && ClassId != 95) || !Dry(X,Y) || !Dry(X+1,Y) || !Dry(X,Y+1) || !Dry(X+1,Y+1))
				continue;
			// A coprime stride visits all 64 candidate sites without replacement.
			const uint32 Seed = HashCombineFast(GetTypeHash(Key), uint32(Id)*2654435761u);
			int32 Remaining = 1 + int32((Seed >> 12) & 3);
			for (int32 N = 0; N < 64 && Remaining; ++N)
			{
				const int32 Pick = (int32(Seed & 63) + N*21) & 63;
				const int32 U = X*8 + Pick%8, V = Y*8 + Pick/8;
				if (U == 0 || V == 0 || U == Side-1 || V == Side-1 || Blocked[V][U]) continue;
				const FVector2D P(U*Pitch + Pitch/2, V*Pitch + Pitch/2);
				if (DistrictWeight(Base.X+P.X, Base.Y+P.Y) < .01) break;
				const uint32 Style = HashCombineFast(Seed, uint32(Pick)*2246822519u) & 0x7fffffffu;
				const bool bPalm = Occupied[Y][X] && ClassId == 10 && Key.Y > -150 && Style%6 == 0;
				Tree(Detail, FVector(P, Ground.Z(P)), 580 + Style%311, bPalm ? Style|0x80000000u : Style);
				for (int32 J = V-1; J <= V+1; ++J)
				for (int32 I = U-1; I <= U+1; ++I)
					Blocked[J][I] = true;
				--Remaining;
			}
		}
	}
};

struct FResident
{
	TWeakObjectPtr<UProceduralMeshComponent> Mesh;
	FGround Ground;
};
} // namespace PaperFL

struct FPaperFloridaStream
{
	TSharedRef<PaperFL::FCatalog, ESPMode::ThreadSafe> Catalog = MakeShared<PaperFL::FCatalog, ESPMode::ThreadSafe>();
	TFuture<TUniquePtr<PaperFL::FTile>> Pending;
	TMap<FIntPoint, PaperFL::FResident> Tiles;
	FIntPoint LastCenter = FIntPoint(MAX_int32, MAX_int32);
	TArray<FIntPoint> Wanted;
};

AViceVersaGeography::AViceVersaGeography()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Geography")));
}

void AViceVersaGeography::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0))
		StreamAt(Player->GetActorLocation(), Player);
}

void AViceVersaGeography::PreviewAt(FVector Location)
{
#if WITH_EDITOR
	if (GetWorld() && GetWorld()->WorldType == EWorldType::Editor)
		StreamAt(Location, nullptr);
#endif
}

void AViceVersaGeography::StreamAt(const FVector& Focus, APawn* Player)
{
	using namespace PaperFL;
	if (!PaperMaterial || Focus.ContainsNaN()) return;
	if (!Stream) Stream = MakeShared<FPaperFloridaStream, ESPMode::ThreadSafe>();
	auto& S = *Stream;
	constexpr int32 Horizon = 5;
	const FName DistantTag(TEXT("PF_Distant"));
	const FIntPoint Center(FMath::FloorToInt32(Focus.X / TileCm), FMath::FloorToInt32(Focus.Y / TileCm));
	auto Distance = [Center](FIntPoint K)
	{
		return FMath::Max(FMath::Abs(K.X-Center.X), FMath::Abs(K.Y-Center.Y));
	};

	if (S.LastCenter != Center)
	{
		S.LastCenter = Center;
		S.Wanted.Reset();
		for (auto It = S.Tiles.CreateIterator(); It; ++It)
		{
			if (Distance(It.Key()) <= Horizon) continue;
			if (auto* Comp = It.Value().Mesh.Get()) Comp->DestroyComponent();
			It.RemoveCurrent();
		}
		for (int32 Y = -Horizon; Y <= Horizon; ++Y)
		for (int32 X = -Horizon; X <= Horizon; ++X)
		{
			const FIntPoint K = Center + FIntPoint(X,Y);
			const FResident* Resident = S.Tiles.Find(K);
			const auto* Mesh = Resident ? Resident->Mesh.Get() : nullptr;
			// Promote before the player arrives. Leave one extra tile of margin on exit.
			if (!Resident || (Distance(K) <= StreamRadius && (!Mesh || Mesh->ComponentHasTag(DistantTag))) ||
				(Distance(K) > StreamRadius+1 && Mesh && !Mesh->ComponentHasTag(DistantTag)))
				S.Wanted.Add(K);
		}
		S.Wanted.Sort([Center](FIntPoint A, FIntPoint B)
		{
			return (A-Center).SizeSquared() > (B-Center).SizeSquared();
		});
	}

	if (S.Pending.IsValid() && S.Pending.IsReady())
	{
		TUniquePtr<FTile> Tile = S.Pending.Consume();
		const FIntPoint K = Tile->Key;
		const bool bNear = Tile->Solid.bEnableCollision;
		if (Distance(K) <= Horizon && bNear == (Distance(K) <= StreamRadius))
		{
			if (FResident* Old = S.Tiles.Find(K))
				if (auto* Previous = Old->Mesh.Get()) Previous->DestroyComponent();
			FResident& Resident = S.Tiles.Add(K);
			Resident.Ground = Tile->Ground;
			S.Wanted.Remove(K);
			if (Tile->Solid.ProcVertexBuffer.Num() || Tile->Detail.ProcVertexBuffer.Num())
			{
				auto* Mesh = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient | RF_DuplicateTransient | RF_TextExportTransient);
				Resident.Mesh = Mesh;
				Mesh->SetWorldLocation(Origin(K));
				Mesh->SetCanEverAffectNavigation(false);
				Mesh->SetGenerateOverlapEvents(false);
				Mesh->SetCastShadow(false);
				Mesh->bUseAsyncCooking = true;
				Mesh->bUseComplexAsSimpleCollision = true;
				if (!bNear) Mesh->ComponentTags.Add(DistantTag);
				Mesh->SetCollisionProfileName(Player && bNear ? TEXT("BlockAll") : TEXT("NoCollision"));
				Mesh->SetMaterial(0, PaperMaterial);
				Mesh->SetMaterial(1, PaperMaterial);
				Mesh->RegisterComponent();
				if (Tile->Detail.ProcVertexBuffer.Num()) Mesh->SetProcMeshSection(1, Tile->Detail);
				if (Tile->Solid.ProcVertexBuffer.Num())
				{
					Tile->Solid.bEnableCollision = Player != nullptr && bNear;
					Mesh->SetProcMeshSection(0, Tile->Solid);
				}
			}
		}
	}
	if (!S.Pending.IsValid() && S.Wanted.Num())
	{
		const FIntPoint K = S.Wanted.Pop(EAllowShrinking::No);
		const bool bNear = Distance(K) <= StreamRadius;
		S.Pending = Async(EAsyncExecution::ThreadPool, [K, Catalog = S.Catalog, bNear]()
		{
			auto Tile = MakeUnique<FTile>();
			Tile->Solid.bEnableCollision = bNear;
			Tile->Build(*Catalog, K);
			return Tile;
		});
	}

	// On a long teleport the pawn can land on the fallback plane before the DEM cooks.
	if (Player)
	{
		if (const auto* Tile = S.Tiles.Find(Center))
		{
			const double Z = Tile->Ground.Z(FVector2D(Focus - Origin(Center)));
			if (Z > 0 && Focus.Z < Z + 5 && Focus.Z > -100)
				Player->SetActorLocation(FVector(Focus.X, Focus.Y, Z+105), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
}

void AViceVersaGeography::EndPlay(const EEndPlayReason::Type Reason)
{
	Stream.Reset();
	Super::EndPlay(Reason);
}

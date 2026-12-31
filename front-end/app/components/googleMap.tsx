"use client";

import { useState } from "react";
import {
  APIProvider,
  Map,
  AdvancedMarker,
} from "@vis.gl/react-google-maps";

type Coordinates = {
  lat: number;
  lng: number;
};

type MapProps = {
  onLocationSelect: (coordinates: Coordinates) => void;
};

export default function GoogleMap({ onLocationSelect }: MapProps) {
  const [location, setLocation] = useState<Coordinates | null>(null);

  return (
    <APIProvider apiKey={process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY!}>
      <Map
        defaultCenter={{ lat: -37.8136, lng: 144.9631 }}
        defaultZoom={12}
        mapId="DEMO_MAP_ID"
        clickableIcons={false}
        style={{
          width: "100%",
          height: 400,
          border: "3px solid Green",
          borderRadius: 12,
        }}
        onClick={(event) => {
          const coordinates = event.detail.latLng;

          if (coordinates) {
            setLocation(coordinates);
            onLocationSelect(coordinates);
          }
        }}
      >
        {location && <AdvancedMarker position={location} />}
      </Map>
    </APIProvider>
  );
}
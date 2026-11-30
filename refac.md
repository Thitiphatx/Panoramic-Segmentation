# Refactor project

## Goal
- improve speed of the project usage
- more detail information

## what to do
### Worker
- flow: get job -> check the database (is already done) -> do segment -> save result into storage + database
- segment flow changes: 1 sequence will have 4 camera ["00", "02", "03"] which "02" and "03" require undistort before feed to the segment model (fisheye image) then convert output into 1 mp4 file with timestamps.txt
- timestamps: store each frame data as current metadata with timestamp of the mp4 result too this for mapping on frontend video player.
- timestamps: store lat, lon, class found list (class_name: percent), ... (still same as current frame metadata)
### Database
- Frame, Frame Result table will be removed
- Database syncing will have to convert all frame into video (all camera 00 - 04)
- Sequence column should be (id, status, preview, info(metadata rename to info) )

### Backend
- Nothing much change in backend it should be stream endpoint to stream mp4 both result, raw to the frontend

### Frontend
- Change whole sequence detail page i suggest to rewrite.
- viewer: change from single frame to video player with 4 view in the same time
- viewer: should stream 8 video at time (each view with it segment result video overlay ontop it)
- viewer: video controller should be 1 handle all video at time.
- frame detail: read the timestamps from result to display lat,lon,... of pause frame

## Usefuls
- minio bucket structure
    - raw data (use for do segment): /pano-segment/raw/[sequence_id]/image_[camera_id]/(data_rect (for 00-01) || data_rgb (for 02-03))
    - each frame detail: /pano-segment/raw/[sequence_id]/oxts
    - result data (store segment result): /pano-segment/result/[sequence_id]/image_[camera_id]/(result || raw).mp4
    - each frame result data (metadata): /pano-segment/result/[sequence_id]/image_[camera_id]/timestamps.json
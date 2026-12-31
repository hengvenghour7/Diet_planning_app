import * as React from 'react';
import type { SlideProps } from "@mui/material/Slide";

import Grid from '@mui/material/Grid';
import Box from '@mui/material/Box';
import type { SnackbarOrigin } from '@mui/material/Snackbar';
import { Button, Snackbar, Alert, Slide } from "@mui/material";

interface State extends SnackbarOrigin {
  open: boolean;
}

type alertProps = {
  
  alertText: String;
  onSubmit: () => Promise<boolean>;
}

const SlideLeft = React.forwardRef<unknown, SlideProps>(
  function SlideRight(props, ref) {
    return <Slide {...props} ref={ref} direction="left" />;
  }
);


export default function PositionedSnackbar(alertProp : alertProps) {
  const [state, setState] = React.useState<State>({
    open: false,
    vertical: 'top',
    horizontal: 'center',
  });
  const { vertical, horizontal, open } = state;
  const [open2, setOpen2] = React.useState(false);
  const [status, setStatus] = React.useState<"success" | "error">("success");

  const handleClick = (newState: SnackbarOrigin) => () => {
    setState({ ...newState, open: true });
  };

  const handleClose = () => {
    setState({ ...state, open: false });
  };

  const buttons = (
    // <React.Fragment>
    //   <Grid container sx={{ justifyContent: 'center' }}>
    //     <Grid sx={{ textAlign: 'right' }} size={6}>
    //       <Button onClick={}>
    //         SUBMIT
    //       </Button>
    //     </Grid>
    //   </Grid>
    // </React.Fragment>
     <Button
        variant="contained"
        color="success"
        onClick={ async (e) => {
          let isSucess = await alertProp.onSubmit();
          console.log("ppoo" + isSucess);
          
          handleClick({ vertical: 'top', horizontal: 'right' })();
          setStatus(isSucess ? "success" : "error");
        }}
      >
        Submit
      </Button>
  );

  return (
    <Box sx={{ width: 500 }}>
      {buttons}
      <Snackbar
        anchorOrigin={{ vertical, horizontal }}
        open={open}
        autoHideDuration={1000}
        onClose={handleClose}
        key={vertical + horizontal}
        slots={{ transition: SlideLeft }}
      >
        <Alert
          severity={status}
          variant="filled"
          onClose={() => setOpen2(false)}
        >
          { status == "success" ? alertProp.alertText : "Failed to create" }
        </Alert>
      </Snackbar>
    </Box>
  );
}